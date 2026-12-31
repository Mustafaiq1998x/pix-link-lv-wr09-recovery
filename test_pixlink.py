import io
import struct
import unittest
from contextlib import nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pixlink as app


class Simulation(unittest.TestCase):
    def test_tftp_roundtrip(self):
        files = {app.FILE: bytes(range(256)) * 4, app.RAM: b"data" * 799}
        with app.server(files, "127.0.0.1", "127.0.0.1", 0) as address:
            app.verify_server(files, *address)

    def test_serial_gap_retries(self):
        console = app.Console(None)
        line = b"bc000000: 100000ff 00000000 100000fd 00000000    ................\r\n"
        last = line.replace(b"bc000000", b"bc000010")
        console.cmd = Mock(side_effect=[line + line, last])
        expected = struct.pack("<4I", 0x100000ff, 0, 0x100000fd, 0)
        self.assertEqual(console.read(app.BASE, 32), expected * 2)
        console.cmd.assert_called_with("md.l bc000010 4")

    def test_crc_only_is_not_a_boot(self):
        console = app.Console(None)
        console.wait = Mock(return_value=b"Booting image at 80300000 Verifying Checksum ... OK")
        with self.assertRaises(ValueError):
            console.started(b"80300000")

    def test_ram_addresses(self):
        image = bytes(range(256)) * 3793
        console = app.Console(None)
        console.cmd = Mock()
        console.write = Mock()
        console.started = Mock()

        def read(addr, n):
            if addr == 0x80300000:
                return image[:n]
            i = (addr & 0x1fffffff) - 0x500000 + 64
            return image[i:i+n]

        console.read = read
        console.boot({app.FILE: image, app.RAM: image[64:]})
        console.write.assert_called_once_with(b"bootm 80300000\r")
        console.read = lambda addr, n: bytes(n)
        console.write.reset_mock()
        with self.assertRaises(ValueError):
            console.boot({app.FILE: image, app.RAM: image[64:]})
        console.write.assert_not_called()

    def test_refuse_wrong_target(self):
        c = app.Console(None)
        c.write = Mock()
        good = (b"7628_MP Aug  7 2016 device id 40 15 DRAM:   8 MB "
                b"2: Load system code then write to Flash via TFTP")
        c.wait = Mock(side_effect=[b"CMD>", good, b"Erase Boot Loader Are you sure?(Y/N)"])
        with self.assertRaises(ValueError):
            c.install()
        self.assertNotIn(b"Y", [call.args[0] for call in c.write.call_args_list])

    def test_transfer_confirmation(self):
        c = Mock()
        c.capture.return_value = b"private"
        args = SimpleNamespace(action="install", backup=Mock(), external=False)
        args.backup.read_bytes.return_value = b"private"
        with (patch.object(app, "compatible"), patch.object(app, "transfer", return_value=nullcontext()),
              patch("builtins.input", side_effect=["no", "FLASH 20190211"]),
              redirect_stdout(io.StringIO())):
            with self.assertRaises(ValueError):
                app.run_session(c, {app.FILE: b"example"}, args)
            c.install.assert_not_called()
            app.run_session(c, {app.FILE: b"example"}, args)
            c.install.assert_called_once()

    def test_unmatched_device(self):
        with patch.object(app, "check_image"):
            with self.assertRaisesRegex(ValueError, "Boot region"):
                app.compatible(bytes(app.SIZE), b"")
            with patch.object(app, "BOOT", app.sha256(bytes(0x30000)).hexdigest()):
                with self.assertRaisesRegex(ValueError, "Surviving"):
                    app.compatible(bytes(app.SIZE), b"")
                with self.assertRaisesRegex(ValueError, "erased"):
                    app.compatible(bytes(app.SIZE), bytes(app.END - app.START))

    def test_prepare_verified_fixture(self):
        path = Path("out/mini2019.bin")
        if not path.exists():
            self.skipTest("optional integration fixture missing")
        image = path.read_bytes()
        app.check_image(image)
        with self.assertRaises(ValueError):
            app.check_image(image[:-1] + bytes([image[-1] ^ 1]))


if __name__ == "__main__":
    unittest.main()
