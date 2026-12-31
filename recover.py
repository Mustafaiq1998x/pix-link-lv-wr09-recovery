"""Offline format and identity checks for one PIX-LINK recovery case. Python 3.10+."""
import argparse
from hashlib import sha256
import lzma
from pathlib import Path
import struct
from zipfile import ZipFile, BadZipFile
from zlib import crc32

SIZE = 0x200000
START = 0x50000
SPLIT = 0x5FF06
END = 0x13D1A8
IMAGE = "ef088a9e28a7851a97c3ec8be184bc0d4ac90036313b2634427d6baa76d88910"
DONOR = "cf4e0aee90f85bd3117e12f81e8424282c6eda1351babc1d779829d16a7ca7b8"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_source(path):
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as z:
            matches = [i for i in z.infolist() if i.filename == "LV-WR11_orig.bin"]
            require(len(matches) == 1 and matches[0].file_size == SIZE,
                    "Expected one 2 MiB LV-WR11_orig.bin at archive root")
            data = z.read(matches[0])
    else:
        require(path.stat().st_size == SIZE, "Expected a full 2 MiB source")
        data = path.read_bytes()
    require(sha256(data).hexdigest() == DONOR, "Source differs from documented dump")
    return data


def check_image(image):
    require(len(image) == END - START, "Wrong uImage length")
    magic, hcrc, _, size, load, entry, dcrc = struct.unpack_from(">7I", image)
    require(magic == 0x27051956 and size + 64 == len(image), "Invalid uImage header")
    require(load == entry == 0x80500000, "Unexpected load or entry address")
    require(crc32(image[:4] + bytes(4) + image[8:64]) == hcrc, "Bad header CRC")
    require(crc32(image[64:]) == dcrc, "Bad payload CRC")
    require(sha256(image).hexdigest() == IMAGE, "Not the documented 20190211 image")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=64 << 20)
    system = decoder.decompress(image[0x2480:], max_length=8 << 20)
    require(decoder.eof and len(system) == 3023856, "Unexpected LZMA stream")
    require(b"v28K.MiniRouter.20190211" in system, "Unexpected build")


def recover(donor, backup):
    require(len(backup) == SIZE, "Wrong local backup length")
    require(sha256(donor).hexdigest() == DONOR, "Wrong reference")
    require(backup[:0x30000] == donor[:0x30000], "Boot region differs. Stop.")
    require(backup[SPLIT:END] == donor[SPLIT:END],
            "Surviving firmware differs. This case does not apply.")
    image = donor[START:SPLIT] + backup[SPLIT:END]
    check_image(image)
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="MT7628k.zip or LV-WR11_orig.bin")
    parser.add_argument("backup", type=Path, help="Your private full 2 MiB device backup")
    parser.add_argument("--out", type=Path, help="New directory for two TFTP files")
    args = parser.parse_args()
    try:
        require(args.backup.stat().st_size == SIZE, "Expected a full 2 MiB backup")
        image = recover(read_source(args.source), args.backup.read_bytes())
        print("Boot region and 905890 surviving bytes match. Both CRCs and build verified.")
        for name, blob in (("mini2019.bin", image), ("mini2019-payload.ram", image[64:])):
            print(name, len(blob), sha256(blob).hexdigest())
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            for name, blob in (("mini2019.bin", image), ("mini2019-payload.ram", image[64:])):
                with (args.out / name).open("xb") as f:
                    f.write(blob)
            print("Only mini2019.bin is a complete uImage. Never flash the .ram file.")
    except (OSError, ValueError, BadZipFile, RuntimeError, lzma.LZMAError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
