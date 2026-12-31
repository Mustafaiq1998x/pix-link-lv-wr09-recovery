import unittest
from unittest.mock import Mock, patch
import ethernet as net

NIC = (12, 'test', 'fake')
IP = (net.HOST, 24)


class TestLease(unittest.TestCase):
    def setUp(self):
        self.addresses = [('10.0.0.5', 24)]
        self.state = {NIC: self.addresses}
        self.proc = Mock()
        self.proc.poll.return_value = None
        self.proc.stdin.close.side_effect = lambda: self.addresses.remove(IP)

        def add(index):
            self.assertEqual(index, NIC[0])
            self.addresses.append(IP)
            return self.proc

        self.start = Mock(side_effect=add)
        mocks = patch.multiple(net, choices=lambda: [('wired', NIC)], snapshot=lambda: self.state,
                               start=self.start, check=Mock())
        mocks.start()
        self.addCleanup(mocks.stop)

    def test_release_success(self):
        with net.lease(NIC, Mock()):
            self.assertIn(IP, self.addresses)
        self.assertEqual(self.addresses, [('10.0.0.5', 24)])

    def test_preexisting(self):
        self.addresses.append(IP)
        with net.lease(NIC, Mock()):
            pass
        self.start.assert_not_called()
        self.assertIn(IP, self.addresses)

    def test_cancel_or_failure(self):
        for cancel in (True, False):
            with self.assertRaises(InterruptedError):
                with net.lease(NIC, Mock(side_effect=InterruptedError if cancel else None)):
                    raise InterruptedError
            self.assertNotIn(IP, self.addresses)

    def test_conflicts(self):
        for ip in [(net.DEVICE, 24), (net.HOST, 16)]:
            self.addresses.append(ip)
            with self.assertRaises(RuntimeError):
                net.configured(NIC)
            self.addresses.pop()
        self.state['wifi'] = [('192.168.11.1', 24)]
        with self.assertRaises(RuntimeError):
            net.configured(NIC)

    @patch('ethernet.time.sleep')
    def test_cleanup_warning(self, sleep):
        self.proc.stdin.close.side_effect = None
        with self.assertRaises(net.CleanupError):
            with net.lease(NIC, Mock()):
                pass
