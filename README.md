# PIX-LINK LV-WR09 recovery

**[الدليل الكامل بالعربي](README.ar.md)** · [Recovery log](evidence/boot.txt) · [Checksums](SHA256SUMS) · [Release](https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/tag/v1.0.0)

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

**Safety.** This unit has an internal mains supply. Keep it enclosed and use a safely isolated service connection. Do not handle a powered exposed board. Stop if safe isolation, pinout, voltage levels or flash geometry are uncertain. No pinout is inferred from photographs. Use an isolated wired network and stable power. This old firmware has no security assessment here.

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

Get `MT7628k.zip` from the last thread using an authorized account. The archive member is `LV-WR11_orig.bin`. The [vendor product page](https://www.pix-link.com/lv-wr09-blackwhite) describes the WR09 hardware. The reference is a forum dump, not a vendor release. The repository contains tools and evidence only. Obtain the source separately. Do not use another device's full dump as an update.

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

See [selected evidence](evidence/boot.txt). Run `python -m unittest -v` for offline tests. No script in this release issues flash writes.
