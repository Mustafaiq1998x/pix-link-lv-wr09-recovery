![PIX-Link LV-WR09 Recovery — MT7628 repeater with UART and TFTP](docs/pix-link-recovery.jpg)

# PIX-Link LV-WR09 · MT7628 U-Boot TFTP recovery

[![Latest release](https://img.shields.io/github/v/release/Mustafaiq1998x/pix-link-lv-wr09-recovery?label=release&color=0969da)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/latest) [![Total release downloads](https://img.shields.io/github/downloads/Mustafaiq1998x/pix-link-lv-wr09-recovery/total?label=downloads&color=087665)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases) [![Desktop build](https://img.shields.io/github/actions/workflow/status/Mustafaiq1998x/pix-link-lv-wr09-recovery/desktop.yml?branch=main&label=build)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/actions/workflows/desktop.yml) [![MIT license](https://img.shields.io/github/license/Mustafaiq1998x/pix-link-lv-wr09-recovery?label=license&color=8250df)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/blob/main/LICENSE) [![Windows x64](https://img.shields.io/badge/Windows-x64-0078D4)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/latest/download/pixlink-gui-windows-x64.exe) [![Linux x64](https://img.shields.io/badge/Linux-x64-333333?logo=linux&logoColor=white)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/latest/download/pixlink-gui-linux-x64.tar.gz)

> [!NOTE]
> **Symptoms / Is this for me?**
>
> **`Bad Magic Number,FFFFFFFF at 0xBC050000`** appears as two lines in the [serial log](evidence/boot.txt).
>
> ```text
> ## Booting image at bc050000 ...
> Bad Magic Number,FFFFFFFF
> ```
>
> If the U-Boot menu still opens on an MT7628 with 8 MiB RAM and 2 MiB SPI flash, start with **Check a saved backup**. The recovered `v28K.MiniRouter` build was `v28K.MiniRouter.20190211`. The error and firmware name alone cannot confirm compatibility. Stop if the backup check fails.

> [!CAUTION]
> **Electric shock hazard.** This unit has an internal mains supply. Keep it enclosed and use a safely isolated service connection. Never handle a powered, exposed board.
>
> Stop if you cannot verify isolation, UART pin assignments or signal voltage. Do not infer the pinout from photos.

**[Download mini2019.bin directly · 971,176 bytes](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.0.0/mini2019.bin)** · No forum account required.

**Desktop app · no commands needed**

[Windows x64 (.exe)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.3.0/pixlink-gui-windows-x64.exe) · [Linux x64 (.tar.gz)](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.3.0/pixlink-gui-linux-x64.tar.gz) · [SHA-256](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.3.0/SHA256SUMS.txt)

CLI · [Windows x64 EXE](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.1.0/pixlink-windows-x64.exe) · [Linux x64 executable](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.1.0/pixlink-linux-x64) · [Download checksums](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.1.0/SHA256SUMS.txt)

Firmware SHA-256: `ef088a9e28a7851a97c3ec8be184bc0d4ac90036313b2634427d6baa76d88910`

**[الدليل الكامل بالعربي](README.ar.md)** · [Recovery log](evidence/boot.txt) · [Firmware checksums](SHA256SUMS) · [Desktop v1.3.0](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/tag/v1.3.0) · [MIT License](LICENSE)

If your **PIX-Link LV-WR09** stops at `Bad Magic Number,FFFFFFFF` and still shows the Ralink U-Boot menu, start by checking your own **2MB SPI dump**. This guide covers the MediaTek **MT7628** repeater with 8 MiB RAM and 2 MiB SPI NOR. The tools compare the backup with the documented repair before attempting **U-Boot TFTP recovery**.

## Where to start

| What you have | Next step |
|---|---|
| A device that still reaches U-Boot | Follow the [desktop walkthrough](#desktop-walkthrough) for the Arabic or English GUI on Windows or Linux. |
| A saved 2,097,152-byte flash dump | Choose **Check a saved backup** in the app. This works offline without UART or Ethernet. Keep the dump private. |
| A serial console and a TFTP server | Review the [flash map](#1-record-and-back-up-the-device), [image comparison](#2-identify-the-matching-image) and [RAM test](#3-prove-the-ram-boot) before considering option 2. |
| A different bootloader, failed comparison or no U-Boot prompt | Stop here. This procedure depends on the working bootloader and matching system bytes. |
| A fork of the tools | See [running from source](#running-from-source) and the [license](#license). |

**Keep the files separate.** The full SPI backup contains the device's bootloader, settings and radio calibration. Only the 971,176-byte `mini2019.bin` goes into option 2 after a successful RAM test. The desktop download already contains this image.

## The documented repair

A JPEG upload erased the boot image header on a PIX-LINK repeater. U-Boot still worked. We recovered **v28K.MiniRouter.20190211**, booted it in RAM, wrote only the system image with TFTP option 2, then confirmed a normal flash boot, HTTP 200 and Wi-Fi on a phone.

> **Scope.** One device, likely PCB V1.0. The board photo was blurry. The reference file came from a different model. Only proceed if the byte comparisons below pass. A successful checksum alone does not establish compatibility. This is community repair documentation. The release number belongs to the toolkit.

| Observation | Value |
|---|---|
| SoC / RAM / SPI NOR | MT7628_MP · 8 MiB DDR · 2 MiB SPI, ID `20 40 15` |
| Bootloader | U-Boot 1.1.3, Ralink 4.3.0.0, Aug 7 2016 |
| Serial console | 57600 baud, 8N1, no flow control |
| Symptom | `Bad Magic Number,FFFFFFFF` at `0xBC050000` |
| Working image | `zxrouter` · MIPS standalone · 971,176 bytes · `0xED1A8` |
| Checks | Header CRC32 `E4AB5687` · data CRC32 `60169FBD` |

Verify the flash size and partition boundaries before proceeding. Use an isolated wired network and stable power. This old firmware has no security assessment here.

## Desktop walkthrough

The app includes the verified firmware and a TFTP server for offline use. Try **Prepare firmware files** or **Check a saved backup** without a connected device. A working repeater needs no reflash.

1. Open the Windows EXE or extract the Linux archive in your file manager and launch the executable. Enable execution in file properties if needed. Both builds are unsigned. Switch languages at the top.
2. Read the safety note above. Use an isolated service connection, a voltage-compatible USB UART such as a CH340G, female-to-male Dupont leads and Ethernet. The adapter alone does not guarantee isolation. Connect directly to the repeater. Leave the PC’s IP settings alone. Close PuTTY and Tftpd64.
3. Choose **Guided recovery**, verify the serial port and Ethernet adapter and click **Start recovery**. Switch on at an external switch when prompted. Only check `MT7628 #` if already idle at that prompt. Linux needs serial access and may prompt via Polkit to bind UDP 69 using `pkexec` and system Python 3.9+.
4. The app catches the menu and saves a private 2 MiB backup in `PIX-Link-Recovery` in your home folder. Allow tens of minutes. Never share the backup. A different boot region, surviving firmware or header state stops recovery.
5. After RAM boot, verify the repeater's Wi-Fi or management page. Use a phone for this check. If unsure, finish with RAM only. Option 2 requires explicit confirmation. Keep power stable through writing and the automatic normal boot check.

**Automatic Ethernet in the GUI.** A single wired adapter is preselected. If several appear, choose the direct cable. After the backup matches, approve Windows UAC or Linux Polkit to add `192.168.11.11/24` temporarily. Linux needs iproute2, pkexec and system Python 3.9+. The app leaves DHCP, DNS, gateway and Wi-Fi settings alone. It rejects a conflicting subnet on another adapter. It removes its own address after success, RAM-only, cancellation or failure and leaves an existing matching address in place. If interrupted or cleanup fails, check the selected adapter before retrying. Windows uses [AddIPAddress](https://learn.microsoft.com/en-us/windows/win32/api/iphlpapi/nf-iphlpapi-addipaddress) and Linux uses [ip address](https://man7.org/linux/man-pages/man8/ip-address.8.html) with a four-hour lifetime. The manual network steps below apply to the CLI and manual recovery.

![Guided recovery showing an example serial port](docs/en.png)

One device was recovered with the original procedure. We tested desktop startup on both platforms and checked files locally. We have not repeated the physical flash with the GUI.

## Hardware and automated recovery

Use a USB-to-TTL UART adapter such as a **CH340G**, **female-to-male Dupont jumper wires** where the connectors fit, and a direct Ethernet cable. A CH340G alone does not isolate mains. With power disconnected, use a professionally isolated service connection with verified logic levels and pin labels. Cross TX to RX and RX to TX, connect isolated target-side GND to GND, and leave VCC, 5V and 3V3 supply pins disconnected. Check the actual signal voltage. See [SparkFun adapter information](https://www.sparkfun.com/sparkfun-serial-basic-breakout-ch340g.html) and [UART basics](https://learn.sparkfun.com/tutorials/serial-communication/all).

Use a new folder and verify the unsigned executable against the checksums above. The binaries include Python. The manual sequence was verified on hardware. The packaged automation was tested using simulations, files and CI. It has not been used to reflash the live unit.

### Windows 11 · CLI only

From PowerShell in the download folder:

```powershell
Get-FileHash .\pixlink-windows-x64.exe -Algorithm SHA256
.\pixlink-windows-x64.exe prepare
.\pixlink-windows-x64.exe ports
```

Record the previous wired configuration. In Settings → Network & Internet → Ethernet → IP assignment set `192.168.11.11/24` with no gateway for the isolated link. Close Tftpd64 to use the built-in server. Start from a clean boot, select 4 in PuTTY, then close PuTTY at the idle `MT7628 #` prompt. Substitute your own port.

```powershell
.\pixlink-windows-x64.exe ram --port COM3 --backup trial.backup
```

### Linux x86-64 · CLI only

Use a distribution compatible with Ubuntu 22.04 glibc or newer. Set the same manual Ethernet address in NetworkManager. Verify permission for the serial device, typically via the `dialout` group on Debian/Ubuntu.

```bash
sha256sum pixlink-linux-x64
chmod +x pixlink-linux-x64
./pixlink-linux-x64 prepare
./pixlink-linux-x64 ports
```

On Debian/Ubuntu, install `sudo apt install picocom tftpd-hpa`. Use `picocom -b 57600 /dev/ttyUSB0`, select 4 and exit with Ctrl+A then Ctrl+X. Use [tftpd-hpa](https://manpages.debian.org/testing/tftpd-hpa/in.tftpd.8.en.html) for privileged UDP port 69. On a dedicated repair PC, stop the package's default listener if running. Serve only the two prepared files, readable by the server. Leave the following running in its own terminal.

```bash
sudo in.tftpd --foreground --address 192.168.11.11:69 --secure "$PWD/pix-tftp"
```

In another terminal in the same folder, use your own serial port and run the recovery tool as a regular user.

```bash
./pixlink-linux-x64 ram --port /dev/ttyUSB0 --backup trial.backup --external
```

### Choose one mode

| Mode | Behavior |
|---|---|
| `prepare` (default) | Fetch the pinned GitHub image or use `--image mini2019.bin` offline. Verify SHA-256, CRCs, LZMA and build, then prepare both files in `pix-tftp`. No device access. |
| `ports` | List local serial ports. |
| `backup` | Read 2 MiB to a new `--backup` path. No download. |
| `check` | Compare the existing `--backup` against the verified image without using serial. |
| `ram` | Make a fresh backup, verify compatibility, preload RAM, boot and check console and radio initialization. |
| `install` | Repeat the full RAM workflow and wait for approval before selecting option 2. |

Use a fresh boot and an idle `MT7628 #` prompt for `backup`, `ram` and `install`. Each needs `--port` and a new private backup path outside TFTP. Allow about 25 minutes. The checks require the documented boot region, erased header and matching 905,890 bytes. Never force a mismatch.

For installation replace `ram` with `install` and `trial.backup` with `install.backup` in the platform command. A separate RAM run is optional. Confirm real Wi-Fi or management access, restore the PC's TFTP subnet, then type `FLASH 20190211` only if successful. Any other response cancels. Never interrupt power during a write, even if monitoring times out. Verify the independent reboot in step 5.

The built-in TFTP server binds to `192.168.11.11:69` and serves two files to `192.168.11.8`. With `--external` the tool verifies both files on your local TFTP server instead. Keep the network isolated. The CLI does not change network settings. For source use Python 3.10+, `python -m pip install -r requirements.txt` and `python pixlink.py` with the same options.

## 1. Record and back up the device

Select **4** in the boot menu. Use `version`, `spi id` and `md.b bc050000 40`. The first 64 bytes were FF. The bootloader also reported an unrecognized SPI ID and a bad environment CRC. Neither warning proved the chip was faulty. We did not upgrade U-Boot or run `saveenv`.

| SPI offsets, end excluded | Size | Role on this unit |
|---|---:|---|
| `000000–030000` | 192 KiB | Boot region |
| `030000–040000` | 64 KiB | Environment / settings |
| `040000–050000` | 64 KiB | Factory and RF data |
| `050000–200000` | 1,728 KiB | System slot, including unused space |

At an idle `MT7628 #` prompt, close PuTTY to release the port. In Windows PowerShell, change COM3 to your adapter. Keep backups outside the TFTP folder and outside the repository.

```powershell
.\Backup.ps1 -Port COM3 -OutputFile ..\device.backup
```

The included reader is a portable adaptation of our capture script. It issues Ctrl+C, `version` and `md.l`, checks the line addresses and assembles little-endian words. It starts fresh each run. Budget about 25 minutes. Check for exactly 2,097,152 bytes and ideally compare two independent reads. A dump may contain credentials, network identifiers and uploaded content. Never post it.

## 2. Identify the matching image

The first 4 KiB of the system slot were erased. JPEG frame and scan markers appeared at `0x54324` and `0x544E1`, followed by an end marker at `0x5FD7A`. The surviving bytes from `0x5FF06` onward matched the reference through the end of flash. These offsets describe this specific accident.

| Candidate | Observed result |
|---|---|
| [Brazilian LV-WR09 dump](https://www.youtube.com/watch?v=7iQmRqRih-o) | Same as the previously unsuccessful file. Different bootloader build and defaults. |
| [20160820 and 20180125, WR02M thread](https://4pda.to/forum/index.php?showtopic=741424&st=260#entry68825392) | 2016 CRC passed but boot returned to the prompt. 2018 was compared offline. |
| [WR09 V2 repair](https://4pda.to/forum/index.php?showtopic=741424&st=580) | Same boot region, different 20180616 system bytes. |
| [20190211 inside MT7628k.zip](https://4pda.to/forum/index.php?showtopic=741424&st=780) | Identical boot region and all 905,890 surviving uImage bytes. |

**Optional provenance check.** The direct download above replaces the need for forum access. The following historical steps reproduce the comparison using `MT7628k.zip` and its `LV-WR11_orig.bin` member. The [vendor product page](https://www.pix-link.com/lv-wr09-blackwhite) describes WR09 hardware. The reference came from a community dump. Never flash the full dump.

Run with Python 3.10+ and its standard library. Run without `--out` first for a dry run. The output directory must be new.

```powershell
python recover.py ..\MT7628k.zip ..\device.backup
python recover.py ..\MT7628k.zip ..\device.backup --out ..\pix-tftp
Get-FileHash ..\pix-tftp\* -Algorithm SHA256
```

The tool checks the exact donor hash, boot region and surviving bytes. It joins the donor's `[0x50000,0x5FF06)` with the device's `[0x5FF06,0x13D1A8)`. It verifies the uImage length, addresses, both CRCs, SHA-256, internal LZMA stream and version. It excludes both devices' settings and factory data. A mismatch stops extraction. The full-image SHA-256 is in [SHA256SUMS](SHA256SUMS).

| File | Bytes | Purpose |
|---|---:|---|
| `mini2019.bin` | 971,176 | Complete uImage, **the only file for option 2** |
| `mini2019-payload.ram` | 971,112 | uImage minus the first 64 bytes, RAM preload only |

## 3. Prove the RAM boot

Use a direct Ethernet connection. Set the PC adapter to `192.168.11.11/24` and bind Tftpd64 to it. Serve only the two output files. Start from a clean power-on and select **4**. These commands intentionally do not persist environment changes. Running firmware can still update its own settings.

```text
setenv autostart no
printenv autostart
setenv ipaddr 192.168.11.8
setenv serverip 192.168.11.11
tftpboot 80500000 mini2019-payload.ram
tftpboot 80300000 mini2019.bin
md.l a0500000 4
md.l a0500010 4
md.l a05ed158 4
md.l 80300000 4
```

Expect `autostart=no` and the two exact transfer sizes above. Compare these words. Stop on any mismatch.

```text
a0500000: 08140010 00000000 80000400 00000009
a0500010: 79020102 00000000 000ed168 5c61f70c
a05ed158: 82d0f267 8720be28 38a95b52 00000000
80300000: 56190527 8756abe4 8c86615c 68d10e00
```

We also compared `80500000`, `80500010`, `80502a60` and `805ed158` to their `a05…` aliases. The four words at `80502a60` were `fbb7eced 5c29cd01 2b38a31d 9c41f277`.

```text
setenv autostart yes
printenv autostart
bootm 80300000
```

**Why preload?** A direct boot previously passed CRC and returned. Cached and uncached reads of the entry area showed different builds. The successful run combined a cold start with preloading the payload and then loading the full image. We did not isolate a single cause. We avoided menu option 1 because its apparent load address exceeded 8 MiB. Pressing Enter at an empty prompt can repeat the last command.

**Stop before writing** if the prompt returns, the serial output stalls, or basic service checks fail. We observed `diag init`, Ethernet initialization, `CMD>`, Wi-Fi activity and a response at `192.168.1.254` matching the unit's factory address. Check with a temporary PC address on the management subnet if necessary. Restore the TFTP subnet before writing.

## 4. Install only after a working RAM test

1. Keep TFTP running. From the eCos main `CMD>` prompt we used `reboot`. From `OS>` we first used `cd ..`.
2. Select **2 — Load system code then write to Flash via TFTP**. Check that the warning targets Linux/system code. Never select 7 or 9. Confirm with `Y` only after verifying the target and accepting the erase.
3. Backspace over prefilled values and inspect the echo before each Enter. The first attempt used incorrect addresses because existing characters remained.

| Prompt | Exact value in this case |
|---|---|
| Device IP | `192.168.11.8` |
| Server IP | `192.168.11.11` |
| Linux Kernel filename | `mini2019.bin` |

4. Do not interrupt power. We saw `Bytes transferred = 971176 (ed1a8 hex)`, `Done!`, boot at `bc050000` and `Verifying Checksum ... OK`. The full 2 MiB dump and the `.ram` file must stay out of this prompt.

## 5. Verify a normal reboot

Allow default option **3** with no TFTP transfer. The system loaded 318 settings and initialized `ra0`. With a temporary unused PC address on `192.168.1.0/24`, the management page at [192.168.1.254](http://192.168.1.254/) returned HTTP 200 and the Ethernet address matched the device. The owner saw Wi-Fi on a phone and confirmed normal operation. Restore the PC's previous network settings and close the TFTP server after use.

See [selected evidence](evidence/boot.txt). In the CLI, only `install` can request a permanent flash write. The desktop app asks separately after the RAM test.

## Running from source

Use Python 3.12 as in the [desktop build workflow](.github/workflows/desktop.yml). From the repository root in a fresh virtual environment, install the GUI and CLI dependencies and run the offline tests.

```bash
python -m pip install -r requirements-gui.txt
python -m unittest -v
```

To run the GUI from source, prepare the verified files in `out` and launch the app. The first command downloads the pinned firmware from GitHub. For offline use, add `--image /path/to/mini2019.bin` to that command.

```bash
python pixlink.py prepare --out out
python gui.py
```

| Source | Purpose |
|---|---|
| [gui.py](gui.py) and [desktop_session.py](desktop_session.py) | Bilingual Qt interface, backup, RAM test and flash confirmation |
| [ethernet.py](ethernet.py) | Temporary IPv4 address and cleanup for the selected wired adapter |
| [pixlink.py](pixlink.py) | CLI, UART console, TFTP server and compatibility checks |
| [recover.py](recover.py) | Reconstruct and verify the system image using a matching donor and private backup |

## License

The project's original Python scripts, GUI source, PowerShell script and documentation are available under the [MIT License](LICENSE). Keep the copyright and permission notices with copies or substantial portions of the software.

The MIT grant excludes third-party firmware, including `mini2019.bin` and its RAM payload, device dumps and third-party dependencies. The desktop releases bundle firmware and dependencies. Check their separate terms before redistributing a packaged build.
