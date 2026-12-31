import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import recover as r


class RecoveryTests(unittest.TestCase):
    def test_reject_short_image(self):
        with self.assertRaisesRegex(ValueError, 'length'):
            r.check_image(b'bad')

    def test_reject_wrong_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'data.zip'
            with ZipFile(p, 'w') as z:
                z.writestr('other.bin', b'test')
            with self.assertRaisesRegex(ValueError, 'LV-WR11'):
                r.read_source(p)

    def test_wrong_source(self):
        with self.assertRaisesRegex(ValueError, 'reference'):
            r.recover(bytes(r.SIZE), bytes(r.SIZE))

    def test_boundaries(self):
        donor = bytes(r.SIZE)
        local = bytearray(donor)
        with patch.object(r, 'DONOR', r.sha256(donor).hexdigest()):
            local[1] = 1
            with self.assertRaisesRegex(ValueError, 'Boot'):
                r.recover(donor, local)
            local[1] = 0
            local[r.SPLIT] = 1
            with self.assertRaisesRegex(ValueError, 'Surviving'):
                r.recover(donor, local)
            local[r.SPLIT] = 0
            local[0x40000:r.SPLIT] = b'X' * (r.SPLIT - 0x40000)
            with patch.object(r, 'check_image') as check:
                image = r.recover(donor, local)
                self.assertEqual(image, donor[r.START:r.END])
                check.assert_called_once_with(image)


if __name__ == '__main__':
    unittest.main()
