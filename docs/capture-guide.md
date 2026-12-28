# Capture guide

How to log the music of a DOS program. Set up the capture card first: see [PicoMEM](hardware/picomem.md).

## Log a program

1. Start the log **before** the program, so that the instrument setup is logged as well:

   ```
   PMINIT /opllog 1
   ```

   It shows `Running` and the name of the log file.
2. Run the program with AdLib or Sound Blaster music, and let the music play.
3. Quit, then check the number of lost writes, which should be 0:

   ```
   PMINIT /opllog 2
   ```

4. Stop, which closes the file:

   ```
   PMINIT /opllog 0
   ```

Make one log per tune when you can: `opllog2vgm.py` makes one VGM file from each log.

Silence before the first note does no harm, as the converter removes it.

## Convert to VGM

```
python tools/opllog2vgm.py OPL00001.LOG
python tools/opllog2vgm.py OPL00001.LOG -o theme.vgz --title "Main theme" --game "Some game"
```

| Option | Effect |
|---|---|
| `-o FILE` | Output file. Compressed if the name ends with `.vgz` |
| `--chip opl2`, `--chip opl3` | Force the chip. By default it is detected from the log |
| `--keep-silence` | Keep the silence before the first note |
| `--tail SECONDS` | Time to add after the last write (1 by default) |
| `--title`, `--game` | Names to store in the file |

The timer registers are left out, as they make no sound. VGM has 44,100 steps per second, so a write moves by about 11 us at most, and these errors do not add up.

## Limits

- The first Sound Blaster Pro (2 x OPL2) is not supported by the converter.
- OPL3 conversion has only been tested with small made-up logs.
- Programs that write to the OPL very fast, such as those that play samples through it, have not been tried yet. Check the number of lost writes.
