# qemu-expeed

<!-- Repeated in docs/_templates/footer.html -->
> [!IMPORTANT]
> **Disclaimer**:
> This project is not, in any way whatsoever,
> affiliated to, endorsed by or supported by any of the following entities:
> Nikon Corporation, Socionext Inc., Sony Group Corporation,
> or the QEMU project.
> In case of legal questions about this project,
> [please contact the lead author here](mailto:legal@arnebaeyens.com).

> [!NOTE]
> NIKON, EXPEED, Picture Controls, VR, NEF, Z 6II and Z 7II
> are trademarks or registered trademarks of Nikon Corporation.

## Z 7II support (this fork)
This repository is a fork of
[abaeyens/qemu-expeed](https://github.com/abaeyens/qemu-expeed) by Arne Baeyens;
the branch `z7ii` adds a machine for the Nikon Z 7II.
Everything below this section is the upstream README,
and the upstream project, its documentation and its licence apply unchanged.

What the `z7ii` machine (`-M z7ii`) does:
- It runs the Z 7II firmware update C 1.70 (`Z7_2_0170.bin`, master `eg1840_mas_01700`,
  slave `eg1840_sla_01700`) on the same device models as the `z6ii` machine,
  with the Z 7II memory map and the firmware addresses that differ between the two bodies.
- It boots from reset to live view with the shooting screen,
  auto exposure sets shutter speed and ISO,
  and a shutter press writes `DCIM/100NZ7_2/DSC_0001.JPG` (8256 x 5504),
  or a NEF (8288 x 5520, 14 bits, lossless compressed)
  with `QUALITY=raw`, or both with `QUALITY=raw+jpeg`
  (option of `scripts/emu/run_emulator.sh`: `jpeg`, `raw` or `raw+jpeg`).
- The sensor data is synthetic: the sensor model takes its scene from a NEF given by the user (`NEF=`)
  and scales it by the exposure the firmware programs.
  The pictures therefore show that scene, not what a real Z 7II sensor would record.
- The build and the scripts also run natively on macOS
  (tested on Apple Silicon, macOS 15, Homebrew), with no Docker or Linux VM.
- The `z6ii` machine is unchanged:
  both machines share the source files through a table of bodies,
  and with `MODEL` unset the scripts run the Z 6II as before.

As for the Z 6II, the firmware is not included and must not be redistributed:
download `Z7_2_0170.bin` from Nikon yourself.
To run it (macOS commands; on Linux use `gtk` in place of `cocoa`):
```sh
python3 scripts/unpack_fw_update.py --model z7ii [--firmware-cs PATH/Firmware.cs] -o out Z7_2_0170.bin
NEF=PATH/TO/a_Z7II_picture.NEF
# the firmware's default settings, once
NEF=$NEF MODEL=z7ii QEMU=qemu-9.1.0/build/qemu-system-arm scripts/emu/default_settings.sh
# boot, power on, and keep the window
NEF=$NEF MODEL=z7ii QEMU=qemu-9.1.0/build/qemu-system-arm scripts/emu/run_emulator.sh cocoa
# the same, saving a NEF on shutter release
NEF=$NEF MODEL=z7ii QUALITY=raw QEMU=qemu-9.1.0/build/qemu-system-arm scripts/emu/run_emulator.sh cocoa
```
The macOS build (Homebrew packages, QEMU 9.1.0 source tree, `QEMU_PYTHON`)
and the memory card image on macOS are described in [docs/z7ii.md](docs/z7ii.md).

Known open items (details in [docs/z7ii.md](docs/z7ii.md#open-differences)):
- with JPEG Normal, one JPEG codec job is cut to its destination buffer
  (the file still decodes; Fine and NEF alone are not affected);
- the sensor model takes the exposure from the shutter and gain registers only;
  the gain mode registers are sent as zero and not read,
  and the readout records the release reads (10 and 11) in the synthetic sensor blob are zero;
- the contents of some parameter bank regions are the Z 6II's;
  regions 0x23 and 0x24 differ in a few fields;
- without the slave, the master's writes into 0x40010000..0x4013a2dc are not explained;
- the headers in `programs/` take the Z 7II values with `-DZ6II_BODY_Z7II`, but no program has run
  on the Z 7II yet (no free memory for one is known), and DOOM is not ported to it.

Documentation of this fork: [docs/z7ii.md](docs/z7ii.md) (status, milestones, build and run)
and [docs/z7ii_addresses.md](docs/z7ii_addresses.md) (where each Z 7II address comes from).

A QEMU emulator of the Nikon Z 6II digital camera
and its dual Expeed 6 SoC processors,
capable of running firmware version 1.70 with basic functionality operational
(live view, menu navigation, image playback, stills capture etc.).
You're welcome to use this emulator to study the camera's workings.

Some emulator screenshots, to provide an idea of the current state:

![Row of three emulator screenshot images, showing content similar to that a Nikon Z 6II camera shows on its rear display](
   https://files.arnebaeyens.com:2202/qemu-expeed/screenshot_row.webp)

To run the emulator, you'll need a Z 6II firmware update file version 1.70,
which you should bring yourself.
(For legal reasons, this repo does not include the Nikon firmware or parts thereof.)

You also find a DOOM port,
including the required cross-compilation set up
and a tool to run it on your own camera.
Be warned that doing so may irreversibly damage your camera,
and that doing so is entirely at your own risk.

**Documentation: [qemu-expeed.arnebaeyens.com](https://qemu-expeed.arnebaeyens.com/)**
[![GitHub actions docs badge](
    https://github.com/abaeyens/qemu-expeed/actions/workflows/docs.yml/badge.svg?branch=main)](https://qemu-expeed.arnebaeyens.com)

## Functionality status
Last updated 2026-11-08

| Subject                 | Works ? |
| ----------------------- | ------- |
| photo live view | yes, including i-menu |
| buttons and dials | yes (through keyboard) |
| menus | yes |
| photo playback | yes |
| video live view | partially, has flickering |
| second Expeed develop | yes |
| card slots | XQD and SD |
| stills capture | silent shutter only |
| saving JPEGs and NEFs | yes |
| video recording | partially, file has empty frames |
| live view zoom | partially, zooming out may crash |
| Picture Controls | partially |
| white balance | partially (not accurate) |
| auto exposure | partially (not accurate) |
| audio | internal speaker |
| EVF | no |
| HDMI output | no |
| autofocus | no |
| lens | no |
| VR | no |


## Quick start
The following instructions assume you have a **Linux machine with Docker**.
You'll need about 6 GB of free disk space.
We currently do not support other OSes.

Steps:
1. In a directory of your choice, clone the repository
   and build and start the Docker container:
   ```sh
   git clone https://github.com/abaeyens/qemu-expeed.git
   cd qemu-expeed
   git submodule update --init --recursive

   ./create_dot_env.sh
   docker compose build
   docker compose run --rm app bash
   ```

2. In the container, build the QEMU emulator (this tends to take several minutes):
   ```sh
   ./qemu/apply_and_build.sh
   ```

3. Next, you'll need `Z6_2_0170.bin`, Nikon's firmware update 1.70 for the Z 6II.
   Download it from the Nikon site
   and save it in the root of the `qemu-expeed` directory.

4. In order to be runnable, we must extract the two Expeed executables
   from the firmware update package.
   Run
   ```sh
   ./scripts/unpack_fw_update.py Z6_2_0170.bin
   ```

5. To simulate the sensor, we need a raw picture (NEF).
   Arne provides one of his pictures (`canoe.NEF`), download it by running
   ```sh
   ./sample_pictures/fetch_pictures.sh
   ```

6. The camera's user settings start from the firmware's own defaults.
   Boot the emulator once to generate and save them (takes about one minute):
   ```sh
   ./scripts/emu/default_settings.sh
   ```

7. Finally, launch the emulator:
   ```sh
   ./scripts/emu/run_emulator.sh
   ```
   This command assembles bootable flash images from the unpacked firmware
   and synthetically generated configuration and settings regions.

8. A window opens; after about one minute it shows live view.
   **Wait about one minute more until the terminal prints in red**
   **the message "boot completed".**
   If the display remains black for more than five minutes,
   press `Ctrl + C` to exit and go back to step 7 to retry.

9. The emulator is now ready for interaction.
   The keyboard acts as the camera's buttons.
   - Press F1 in the window to print the button and dial to keyboard key mapping.
     Some important ones:
     MENU: `M`, shutter: `Shift` and `S`, i-menu: `I`, multi selector: arrow keys.
   - The emulator runs slower than real time,
     and as a result actions that are instant on the real camera
     tend to take several seconds on the emulated one.


## Quick start: DOOM in the emulator
The following steps assume that you're **inside the container**
and have a runnable emulator (see steps 1 to 5 above).

Steps:
1. The DOOM game consists of two parts: the game engine,
   already included in this repository as a submodule,
   and `DOOM1.WAD`, which contains the story and art.
   [Download the shareware DOOM 1.9 WAD from here](https://doomwiki.org/wiki/DOOM1.WAD)
   and save it in the root of the `qemu-expeed` directory.
2. Cross-compile DOOM with
   ```sh
   ./programs/doom/build.sh
   ```
   This builds `out/doom_port/doom.bin`.
3. And finally launch the emulator with DOOM:
   ```sh
   EXPEED_AUDIO_WAV=out/doom.wav ./scripts/emu/doom.sh
   ```
   This first boots the machine fully, then enters the camera's menu,
   and subsequently loads the DOOM executable into the emulator's RAM
   and starts it as its own T-Kernel task,
   which then loads `DOOM1.WAD` from the emulated XQD card.
   The virtual speaker output gets saved in `out/doom.wav`.

To run DOOM on a real camera, please see [this guide](docs/run_doom_on_camera.md).


## Documentation
You find the documentation served on
[qemu-expeed.arnebaeyens.com](https://qemu-expeed.arnebaeyens.com/),
with the sources in `docs/`.

I write documentation mostly by hand, which means it takes time.
You can expect it to grow slowly over the coming months.
In the meantime, if you've a particular question, please just ask.


## Contributing
For large changes, please first open an issue
or [send an email](mailto:mail@arnebaeyens.com)
such that we can coordinate our efforts and ease the PR review.

Most of the current C code has been generated with LLMs and is slop.
I'll be cleaning this out part by part, which will take time.
The documentation, like this README, is mostly handwritten.
In your commit messages, please indicate which parts of the diff
where mostly or fully written with LLMs.
(See this repo's commit messages for examples.)
Please no "Co-authored-by \<LLM name\>"
stochastic parrot anthropomorphisation/advertisement.


## Licence
GPL-2.0-or-later: see [COPYING](https://github.com/abaeyens/qemu-expeed/blob/main/COPYING) and the header of each file.

Concerning the Wonder Lantern project,
which also does reverse engineering on Nikon cameras:
this project is independent from Wonder Lantern
and did not copy any material or findings from them.
