# PicoMEM

The [PicoMEM](https://github.com/FreddyVRetro/ISA-PicoMEM) is an ISA card with a Raspberry Pi Pico and a MicroSD slot. The logger is an addition to its firmware, and lives in a fork: [gcielniak/ISA-PicoMEM](https://github.com/gcielniak/ISA-PicoMEM).

The PicoMEM only listens to the ISA bus: a real AdLib or Sound Blaster card must be present, and it is the one that answers and plays. The PicoMEM AdLib emulation is switched off while logging, then restored.

Tested on a PicoMEM 1.14 with a Pico W, next to a Sound Blaster at port 220h. The firmware also builds for the PicoMEM 2, but the logger has not been tried on one.

## Install

1. **Firmware:** the official firmware does not have the logger, so build it from the fork's `main` branch. For a PicoMEM 1.x with a Pico W, with the Pico SDK and `arm-none-eabi-gcc` installed:

   ```
   git clone --recursive https://github.com/gcielniak/ISA-PicoMEM
   cd ISA-PicoMEM/src
   ./PrepareLibs.sh
   cmake -B build -DPICO_BOARD=pico_w -DPICOMEM_BOARD=PICOMEM
   cmake --build build
   ```

2. **Flash:** hold BOOTSEL while connecting the Pico to a computer over USB, then copy the `.uf2` file to the drive that appears. To go back, do the same with an official `.uf2` from the fork's [firmware folder](https://github.com/gcielniak/ISA-PicoMEM/tree/main/firmware).
3. **DOS command:** copy [`PMINIT.EXE`](https://github.com/gcielniak/ISA-PicoMEM/blob/main/drivers/PMINIT.EXE) from the fork to the DOS PC. Older versions do not know `/opllog` or `/oplvgm`.
4. **PicoMEM 1.x only:** disable EMS and PSRAM memory in the PicoMEM BIOS menu. The PSRAM shares its pins with the MicroSD, so logging does not start while it is in use.

## Commands

| Command | Action |
|---|---|
| `PMINIT /opllog 1` | Start. Listens to port 388h, and to the Sound Blaster port of the `BLASTER` variable if there is one |
| `PMINIT /opllog 220` | Start, listens to 388h and to a Sound Blaster at 220h |
| `PMINIT /oplvgm 1` | Start, and write a VGM file instead of a log. A port can be given as with `/opllog` |
| `PMINIT /opllog 2` | Status: file name, buffer size and number of lost writes |
| `PMINIT /opllog 0` | Stop and close the file |

Files are `OPLLOG\OPL00001.LOG`, `OPL00002.LOG`... on the MicroSD, in the [log format](../log-format.md). VGM files have the same numbering: `OPL00003.VGM`... The [capture guide](../capture-guide.md#record-a-vgm-file-directly) tells when to use which.

## Good to know

- The capture buffer holds 4096 writes, or less if the RAM is used by other functions (mainly Wifi / ne2000).
- The data is saved at least every 2 seconds. After a power cut, the file is valid: a log has no end record, and a VGM file can be played, without the last 2 seconds or so.
- Rebooting the PC closes the file.

## Error messages

| Message | What to do |
|---|---|
| `can't create the file on the SD` | Check the MicroSD |
| `disable the EMS and PSRAM memory first` | See step 4 above |
| `port used by another PicoMEM device` | Disable the PicoMEM device that uses the port |
| `SD write failure` | Check the MicroSD and its free space. The log is incomplete |
| `not enough PicoMEM RAM` | Disable Wifi / ne2000 |
| `firmware without OPL Log ?` | Flash the logger firmware |
