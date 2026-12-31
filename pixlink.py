"""Guided recovery for the documented MT7628 / 2 MiB device only."""
import argparse
import os
import re
import socket
import struct
import sys
import time
import urllib.request
from contextlib import contextmanager, nullcontext
from hashlib import sha256
from pathlib import Path
from threading import Event, Thread

from recover import SIZE, START, SPLIT, END, IMAGE, check_image, require

BOOT = "5830037ccd300009cc51f05e275d450a9d35ce7d6e3a24aecab96ff7e1f7c2c8"
HOST, DEVICE = "192.168.11.11", "192.168.11.8"
FILE, RAM = "mini2019.bin", "mini2019-payload.ram"
URL = "https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/releases/download/v1.0.0/" + FILE
PROMPT = rb"MT7628 #\s*$"
BASE = 0xBC000000


def prepare(folder, source=None):
    if source is None:
        source = folder / FILE
    if source.exists():
        require(source.stat().st_size == END - START, "Unexpected file length")
        image = source.read_bytes()
    else:
        require(source == folder / FILE, "No such input file")
        print("Fetching mini2019.bin from GitHub Releases...")
        with urllib.request.urlopen(URL, timeout=45) as reply:
            image = reply.read(END - START + 1)
    check_image(image)
    files = {FILE: image, RAM: image[64:]}
    folder.mkdir(parents=True, exist_ok=True)
    for name, blob in files.items():
        path = folder / name
        if not path.exists():
            with path.open("xb") as out:
                out.write(blob)
        require(path.stat().st_size == len(blob) and path.read_bytes() == blob,
                f"Existing file differs: {path}. Select another folder.")
        print(name, len(blob), sha256(blob).hexdigest())
    return files


def compatible(data, image):
    check_image(image)
    require(len(data) == SIZE, "Expected a 2 MiB device backup")
    require(sha256(data[:0x30000]).hexdigest() == BOOT, "Boot region differs")
    require(data[SPLIT:END] == image[SPLIT - START:], "Surviving 905890 bytes differ")
    require(data[START:START + 64] == b"\xff" * 64, "Header is not erased. Stop.")
    print("Matched boot region, erased header and surviving firmware.")


def send_file(data, peer, host):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as tx:
        tx.bind((host, 0))
        tx.connect(peer)
        tx.settimeout(1)
        for n, pos in enumerate(range(0, len(data) + 1, 512), 1):
            packet = struct.pack("!HH", 3, n) + data[pos:pos+512]
            for _ in range(6):
                tx.send(packet)
                try:
                    if tx.recv(516) == struct.pack("!HH", 4, n):
                        break
                except socket.timeout:
                    pass
            else:
                raise TimeoutError("No TFTP acknowledgement")


@contextmanager
def server(files, host=HOST, client=DEVICE, port=69, listener=None):
    # Only two fixed, verified byte streams. No filesystem lookup or upload path.
    requests = {k.encode(): files[k] for k in (FILE, RAM)}
    stop = Event()
    with (socket.socket(socket.AF_INET, socket.SOCK_DGRAM) if listener is None
          else nullcontext(listener)) as rx:
        if listener is None:
            rx.bind((host, port))
        else:
            require(rx.getsockname() == (host, port), "Unexpected TFTP binding")
        rx.settimeout(0.3)

        def listen():
            while not stop.is_set():
                try:
                    request, peer = rx.recvfrom(1024)
                    if peer[0] != client or not request.startswith(b"\0\1"):
                        continue
                    fields = request[2:].split(b"\0")
                    # Ignore optional RRQ parameters and use the standard 512-byte block.
                    if (len(fields) >= 3 and fields[-1] == b"" and
                            fields[0] in requests and fields[1].lower() == b"octet"):
                        send_file(requests[fields[0]], peer, host)
                except socket.timeout:
                    continue
                except OSError as error:
                    if not stop.is_set():
                        print("TFTP:", error)

        thread = Thread(target=listen, daemon=True)
        thread.start()
        try:
            yield rx.getsockname()
        finally:
            stop.set()
            thread.join(timeout=2)


def verify_server(files, host=HOST, port=69):
    for name, expected in files.items():
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(5)
            sock.bind((host, 0))
            sock.sendto(b"\0\1" + name.encode() + b"\0octet\0", (host, port))
            peer = None
            for n, pos in enumerate(range(0, len(expected) + 1, 512), 1):
                packet, addr = sock.recvfrom(1024)
                peer = peer or addr
                require(addr == peer and addr[0] == host and
                        packet == struct.pack("!HH", 3, n) + expected[pos:pos+512],
                        f"TFTP mismatch for {name}")
                sock.sendto(struct.pack("!HH", 4, n), addr)


@contextmanager
def transfer(files, external):
    if external:
        verify_server(files)
        yield
    else:
        with server(files):
            yield


class Console:
    def __init__(self, port):
        self.port = port

    def wait(self, pattern, seconds=10):
        end = time.monotonic() + seconds
        buf = bytearray()
        while time.monotonic() < end:
            buf.extend(self.port.read(self.port.in_waiting or 1))
            if re.search(rb"Bad (?:Data CRC|Magic Number|Header Checksum)|Unknown command|Retry count exceeded", buf):
                raise ValueError("Console reported an error")
            if re.search(pattern, buf):
                return bytes(buf)
            if re.search(PROMPT, buf) or len(buf) > 512000:
                raise ValueError("Unexpected return to U-Boot or excess output")
        raise TimeoutError("Console timeout. Check the device before retrying.")

    def write(self, value):
        self.port.write(value)
        self.port.flush()

    def cmd(self, text, expect=None):
        self.write(text.encode() + b"\r")
        reply = self.wait(PROMPT, 25)
        require(text.encode() in reply and (expect is None or expect in reply),
                "Unexpected reply to " + text)
        return reply

    def read(self, address, length):
        require(length % 16 == 0, "Read must be line aligned")
        result = bytearray()
        retries = 0
        while len(result) < length:
            addr = address + len(result)
            amount = min(4096, length - len(result))
            reply = self.cmd(f"md.l {addr:x} {amount // 4:x}")
            before = len(result)
            for row in reply.splitlines():
                match = re.match(rb"^([0-9a-fA-F]{8}): ((?:[0-9a-fA-F]{8} ){4})", row)
                if not match:
                    continue
                if int(match[1], 16) != address + len(result):
                    break
                result.extend(struct.pack("<4I", *(int(w, 16) for w in match[2].split())))
                if len(result) - before == amount:
                    break
            retries = 0 if len(result) - before == amount else retries + 1
            require(retries < 10, "Too many incomplete serial reads")
        return bytes(result)

    def capture(self, path, progress=None):
        require(not path.exists(), "Choose a new private backup path")
        self.write(b"\x03")
        self.wait(PROMPT, 3)
        self.cmd("version", b"U-Boot 1.1.3 (Aug  7 2016")
        self.cmd("spi id", b"device id: 20 40 15")
        require(self.read(BASE, 16) == self.read(BASE + SIZE, 16), "Check flash size")
        data = bytearray()
        for off in range(0, SIZE, 16384):
            data.extend(self.read(BASE + off, 16384))
            if progress:
                progress(len(data), SIZE)
            else:
                print(f"Backup {len(data) * 100 // SIZE}%", end="\r", flush=True)
        with open(path, "xb", opener=lambda p, flags: os.open(p, flags, 0o600)) as out:
            out.write(data)
        require(path.read_bytes() == data, "Backup readback failed")
        print("\nPrivate backup:", path, sha256(data).hexdigest())
        return bytes(data)

    def boot(self, files):
        self.cmd("setenv autostart no")
        self.cmd("printenv autostart", b"autostart=no")
        self.cmd("setenv ipaddr " + DEVICE)
        self.cmd("setenv serverip " + HOST)
        for address, name in ((0x80500000, RAM), (0x80300000, FILE)):
            self.cmd(f"tftpboot {address:x} {name}",
                     f"Bytes transferred = {len(files[name])} ".encode())
        for alias in (0x80500000, 0xA0500000):
            for pos in (0, 16, 0x2A60, len(files[RAM]) - 16):
                require(self.read(alias + pos, 16) == files[RAM][pos:pos+16],
                        "RAM readback mismatch")
        require(self.read(0x80300000, 64) == files[FILE][:64], "Header mismatch")
        self.cmd("setenv autostart yes")
        self.cmd("printenv autostart", b"autostart=yes")
        self.write(b"bootm 80300000\r")
        self.started(b"80300000")

    def started(self, address):
        reply = self.wait(rb"CMD>", 120)
        require(b"Booting image at " + address in reply and
                b"Verifying Checksum ... OK" in reply and b"diag init" in reply and
                b"Init device 'ra0'" in reply and b"MT7628 #" not in reply,
                "Incomplete boot evidence")
        print("System console and ra0 initialized at", address.decode())
        return reply

    def field(self, label, value):
        prompt = self.wait(b"Input " + label + rb"[^\r\n]*==\s*:")
        time.sleep(0.3)
        old = (prompt + self.port.read_all()).rsplit(b":", 1)[1].strip()
        require(re.fullmatch(rb"[-a-zA-Z0-9_.]{0,70}", old), "Unexpected default")
        for _ in old:
            self.write(b"\x08")
            time.sleep(0.03)
        time.sleep(0.2)
        erased = self.port.read_all()
        require(not old or erased.count(b"\x08") >= len(old), "No erase echo")
        for char in value:
            self.write(char.encode())
            time.sleep(0.03)
        time.sleep(0.2)
        require(self.port.read_all() == value.encode(), "Field echo mismatch")
        self.write(b"\r")

    def install(self):
        self.write(b"\r")
        self.wait(rb"CMD>\s*$", 4)
        self.write(b"reboot\r")
        menu = self.wait(rb"Normal Mode!", 30)
        require(all(word in menu for word in (b"7628_MP", b"Aug  7 2016",
                b"device id 40 15", b"8 MB",
                b"2: Load system code then write to Flash via TFTP")), "Menu mismatch")
        self.write(b"2")
        warn = self.wait(rb"Are you sure\?\(Y/N\)")
        require(b"2: System Load Linux Kernel then write to Flash via TFTP" in warn
                and b"Erase Linux in Flash then burn new one" in warn
                and not re.search(rb"boot loader|allfile|uboot", warn, re.I),
                "Wrong erase target")
        print("Option 2. Do not interrupt power. If monitoring stops, inspect UART.")
        self.write(b"Y")
        self.field(b"device IP", DEVICE)
        self.field(b"server IP", HOST)
        self.field(b"Linux Kernel filename", FILE)
        result = self.started(b"bc050000")
        require(b"Bytes transferred = 971176 " in result and b"Done!" in result,
                "Check write status manually")
        print("Flash boot observed. Verify default option 3 on the next reboot.")


def run_session(console, files, args):
    backup = console.capture(args.backup)
    if args.action == "backup":
        return
    compatible(backup, files[FILE])
    with transfer(files, args.external):
        console.boot(files)
        if args.action == "install":
            print("Verify real Wi-Fi or management access. Restore the TFTP subnet.")
            answer = input("Only after successful service checks, type FLASH 20190211: ")
            require(answer == "FLASH 20190211", "Cancelled before flash")
            require(args.backup.read_bytes() == backup, "Backup changed")
            if args.external:
                verify_server(files)
            console.install()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", nargs="?", choices=["prepare", "check", "ports", "backup", "ram", "install"],
                   default="prepare")
    p.add_argument("--image", type=Path, help="Local mini2019.bin instead of download")
    p.add_argument("--out", type=Path, default=Path("pix-tftp"))
    p.add_argument("--backup", type=Path, default=Path("device.backup"))
    p.add_argument("--port", help="COM3 or /dev/ttyUSB0")
    p.add_argument("--external", action="store_true", help="Use a separate local TFTP server")
    args = p.parse_args()
    if args.action == "ports":
        from serial.tools.list_ports import comports
        for port in comports():
            print(port.device, port.description)
        return
    files = {} if args.action == "backup" else prepare(args.out, args.image)
    if args.action == "prepare":
        print("Verified. Use --help for guided hardware modes.")
        return
    if args.action == "check":
        require(args.backup.stat().st_size == SIZE, "Wrong backup length")
        compatible(args.backup.read_bytes(), files[FILE])
        return
    require(args.port, "Specify --port and start at an idle MT7628 # prompt")
    require(not args.backup.resolve().is_relative_to(args.out.resolve()),
            "Keep private backups outside the TFTP folder")
    if args.action in ("ram", "install"):
        with transfer(files, args.external):
            print("TFTP preflight passed")
    import serial
    print("Reading a fresh backup. Allow about 25 minutes.")
    with serial.Serial(args.port, 57600, timeout=0.1, write_timeout=3) as port:
        time.sleep(0.3)
        require(not port.in_waiting, "Wait for an idle U-Boot prompt")
        run_session(Console(port), files, args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, EOFError, ImportError, KeyboardInterrupt) as err:
        print("Stopped:", err, file=sys.stderr)
        print("If option 2 started, keep power connected and check UART.", file=sys.stderr)
        sys.exit(1)
