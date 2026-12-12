#!/usr/bin/env python3
# This work is licensed under the terms of the GNU GPL, version 2 or later.
# See the COPYING file in the top-level directory.
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run a drive_poweron.py timeline script without gdb.

drive_poweron.py writes its timeline as a gdb Python script and runs it with gdb-multiarch. Where
there is no gdb-multiarch (macOS on Apple Silicon, for one), this module stands in for the part of
gdb's Python API that script uses and speaks the GDB remote serial protocol to QEMU's gdbstub
itself:

    python3 scripts/emu/rsp_gdb.py TIMELINE.py

Supported: gdb.execute() of "target remote PATH" (a unix socket), "continue", "maint packet ...",
"restore FILE binary ADDR", "dump binary memory FILE START END" and "echo TEXT" (the "set",
"handle" and "maint flush" commands are accepted and ignored); gdb.Breakpoint("*ADDR",
gdb.BP_HARDWARE_BREAKPOINT); gdb.events.stop; gdb.inferiors() and their threads;
gdb.selected_inferior().read_memory(); gdb.parse_and_eval() of a register ($pc, $lr, $sp, $cpsr,
$rN). Like gdb, "continue" from a breakpoint's address first steps the stopped core over it.
"""
import os
import re
import socket
import sys
import types

BP_HARDWARE_BREAKPOINT = 1
CHUNK = 0x400  # bytes per m/M packet, well under QEMU's packet limit
REGS = {"pc": 15, "lr": 14, "sp": 13, "cpsr": 0x19}


class MemoryError(Exception):  # noqa: A001 -- gdb's own name
    pass


class error(RuntimeError):  # noqa: N801 -- gdb's own name
    pass


class StopEvent:
    pass


class SignalEvent(StopEvent):
    def __init__(self, sig):
        self.stop_signal = sig


class BreakpointEvent(StopEvent):
    def __init__(self, bps):
        self.breakpoints = bps
        self.breakpoint = bps[0]


class _Registry:
    def __init__(self):
        self._cbs = []

    def connect(self, cb):
        self._cbs.append(cb)

    def disconnect(self, cb):
        self._cbs.remove(cb)

    def fire(self, ev):
        for cb in list(self._cbs):
            cb(ev)


events = types.SimpleNamespace(stop=_Registry())


class _Remote:
    def __init__(self):
        self.sock = None
        self.buf = b""
        self.ack = True
        self.thread = None  # the selected thread id, as the stub writes it

    def connect(self, target):
        if target.startswith("unix:"):
            target = target[5:]
        if ":" in target and not os.path.exists(target):
            host, port = target.rsplit(":", 1)
            self.sock = socket.create_connection((host or "localhost", int(port)))
        else:
            self.sock = socket.socket(socket.AF_UNIX)
            self.sock.connect(target)
        self.request("qSupported:swbreak+;hwbreak+")
        if self.request("QStartNoAckMode") == "OK":
            self.ack = False
        reply = self.request("?")
        self._stopped(reply, fire=False)

    def _read_byte(self):
        while not self.buf:
            data = self.sock.recv(65536)
            if not data:
                raise error("the remote closed the connection")
            self.buf += data
        b, self.buf = self.buf[:1], self.buf[1:]
        return b

    def _send(self, payload):
        body = payload.encode("latin-1")
        pkt = b"$" + body + b"#%02x" % (sum(body) & 0xFF)
        while True:
            self.sock.sendall(pkt)
            if not self.ack:
                return
            c = self._read_byte()
            while c not in (b"+", b"-"):
                c = self._read_byte()
            if c == b"+":
                return

    def _recv(self):
        while True:
            c = self._read_byte()
            if c == b"$":
                break
        body = b""
        while True:
            c = self._read_byte()
            if c == b"#":
                break
            body += c
        self._read_byte()
        self._read_byte()
        if self.ack:
            self.sock.sendall(b"+")
        # run-length encoding: X*N repeats X (N - 29) more times
        out, i = bytearray(), 0
        while i < len(body):
            if body[i : i + 1] == b"*" and out:
                out += out[-1:] * (body[i + 1] - 29)
                i += 2
            else:
                out += body[i : i + 1]
                i += 1
        return out.decode("latin-1")

    def request(self, payload):
        self._send(payload)
        while True:
            r = self._recv()
            if r.startswith("O") and r != "OK" and re.fullmatch(r"O[0-9a-fA-F]*", r):
                sys.stdout.write(bytes.fromhex(r[1:]).decode("latin-1"))
                continue
            return r

    def _stopped(self, reply, fire=True):
        if reply.startswith(("W", "X")):
            raise error("the remote ended: " + reply)
        if not reply.startswith(("T", "S")):
            raise error("not a stop reply: " + reply)
        sig = int(reply[1:3], 16)
        m = re.search(r"thread:([^;]+);", reply)
        if m:
            self.select(m.group(1))
        if not fire:
            return
        pc = self.reg(15)
        hit = [b for b in _breakpoints if b.address == pc] if sig == 5 else []
        events.stop.fire(BreakpointEvent(hit) if hit else SignalEvent(sig))

    def select(self, tid):
        if self.request("Hg" + tid) != "OK":
            raise error("cannot select thread " + tid)
        self.request("Hc" + tid)
        self.thread = tid

    def threads(self):
        out, r = [], self.request("qfThreadInfo")
        while r.startswith("m"):
            out += r[1:].split(",")
            r = self.request("qsThreadInfo")
        return out

    def reg(self, n):
        r = self.request("p%x" % n)
        if not re.fullmatch(r"[0-9a-fA-F]{8,}", r):
            raise error("cannot read register %d: %s" % (n, r))
        return int.from_bytes(bytes.fromhex(r[:8]), "little")

    def read(self, addr, n):
        out = bytearray()
        while len(out) < n:
            k = min(CHUNK, n - len(out))
            r = self.request("m%x,%x" % (addr + len(out), k))
            if r.startswith("E") or len(r) != 2 * k:
                raise MemoryError("Cannot access memory at address %#x" % (addr + len(out)))
            out += bytes.fromhex(r)
        return bytes(out)

    def write(self, addr, data):
        for o in range(0, len(data), CHUNK):
            part = data[o : o + CHUNK]
            if self.request("M%x,%x:%s" % (addr + o, len(part), part.hex())) != "OK":
                raise MemoryError("Cannot access memory at address %#x" % (addr + o))

    def cont(self):
        if any(b.address == self.reg(15) for b in _breakpoints):
            # step the stopped core over the breakpoint under it, as gdb does
            for b in _breakpoints:
                self.request("z1,%x,4" % b.address)
            reply = self.request("s")
            for b in _breakpoints:
                self.request("Z1,%x,4" % b.address)
            if not reply.startswith("T05"):  # a pause came first
                self._stopped(reply)
                return
            self._stopped(reply, fire=False)
        self._stopped(self.request("c"))


_remote = _Remote()
_breakpoints = []


class Breakpoint:
    def __init__(self, spec, type=BP_HARDWARE_BREAKPOINT, internal=False):  # noqa: A002
        if not spec.startswith("*"):
            raise error("only *ADDRESS breakpoints: " + spec)
        self.address = int(spec[1:], 0) & ~1
        self.location = spec
        if _remote.request("Z1,%x,4" % self.address) != "OK":
            raise error("cannot set a hardware breakpoint at %#x" % self.address)
        _breakpoints.append(self)

    def delete(self):
        if self in _breakpoints:
            _breakpoints.remove(self)
            _remote.request("z1,%x,4" % self.address)


class _Memory(bytes):
    def tobytes(self):
        return bytes(self)


class InferiorThread:
    def __init__(self, num, tid):
        self.num = num
        self.ptid = tid

    def switch(self):
        _remote.select(self.ptid)


class Inferior:
    num = 1

    def threads(self):
        return tuple(InferiorThread(i + 1, t) for i, t in enumerate(_remote.threads()))

    def read_memory(self, addr, length):
        return _Memory(_remote.read(int(addr), int(length)))

    def write_memory(self, addr, data):
        _remote.write(int(addr), bytes(data))


_inferior = Inferior()


def inferiors():
    return (_inferior,)


def selected_inferior():
    return _inferior


def parse_and_eval(expr):
    m = re.fullmatch(r"\$(pc|lr|sp|cpsr|r(\d+))", expr.strip())
    if not m:
        raise error("only registers: " + expr)
    return _remote.reg(REGS.get(m.group(1), int(m.group(2) or 0)))


def _unescape(text):
    return text.encode("latin-1").decode("unicode_escape")


def execute(cmd, from_tty=False, to_string=False):
    cmd = cmd.strip()
    out = ""
    if cmd.startswith(("set ", "handle ", "maint flush")):
        pass
    elif cmd.startswith("target remote "):
        _remote.connect(cmd.split(None, 2)[2])
    elif cmd in ("continue", "c"):
        _remote.cont()
    elif cmd.startswith("maint packet "):
        out = _remote.request(cmd[len("maint packet ") :])
        if out.startswith("E"):
            raise error("remote: " + out)
    elif cmd.startswith("restore "):
        _, path, kind, addr = cmd.split()
        if kind != "binary":
            raise error("restore: only binary files")
        _remote.write(int(addr, 0), open(path, "rb").read())
    elif cmd.startswith("dump binary memory "):
        path, start, end = cmd.split()[3:6]
        start, end = int(start, 0), int(end, 0)
        open(path, "wb").write(_remote.read(start, end - start))
    elif cmd.startswith("echo "):
        out = _unescape(cmd[5:])
    else:
        raise error("not supported without gdb: " + cmd)
    if to_string:
        return out
    if out:
        sys.stdout.write(out)
        sys.stdout.flush()
    return None


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.modules["gdb"] = sys.modules[__name__]
    path = sys.argv[1]
    code = compile(open(path).read(), path, "exec")
    exec(code, {"__name__": "__main__", "__file__": path})


if __name__ == "__main__":
    main()
