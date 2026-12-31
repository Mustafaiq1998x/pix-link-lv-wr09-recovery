"""Lease only the recovery address. Never rewrite adapter profiles."""
import base64
import os
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from ipaddress import IPv4Network, IPv4Address
from pixlink import HOST, DEVICE

NETWORK = IPv4Network(HOST + '/24', strict=False)


class CleanupError(RuntimeError):
    pass


def interfaces():
    from PySide6.QtNetwork import QNetworkInterface as NIC
    return NIC.allInterfaces()


def key(n):
    return (n.index(), n.name(), n.hardwareAddress())


def choices():
    from PySide6.QtNetwork import QNetworkInterface as NIC
    return [(n.humanReadableName(), key(n)) for n in interfaces()
            if n.type() == NIC.InterfaceType.Ethernet and n.index() > 0]


def snapshot():
    return {key(n): [(a.ip().toString(), a.prefixLength()) for a in n.addressEntries()
                     if a.ip().toIPv4Address()] for n in interfaces()}


def configured(adapter):
    state = snapshot()
    if adapter not in state or adapter not in [item[1] for item in choices()]:
        raise RuntimeError('Ethernet adapter changed')
    for other, addresses in state.items():
        for address, prefix in addresses:
            if IPv4Address(address) in NETWORK:
                if other != adapter or address == DEVICE or (address == HOST and prefix != 24):
                    raise RuntimeError('Conflicting 192.168.11.x network or address')
    return (HOST, 24) in state[adapter]


# A separate helper holds the exact Windows address context or Linux alias.
# EOF from the unelevated application releases it even if the GUI exits.
WIN = r"""
$ErrorActionPreference='Stop'
$owner=Get-Process -Id OWNER_ID
Add-Type -Name Lease -Namespace Pix -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("iphlpapi.dll")]
public static extern uint AddIPAddress(uint address,uint mask,uint index,out uint ctx,out uint inst);
[System.Runtime.InteropServices.DllImport("iphlpapi.dll")]
public static extern uint DeleteIPAddress(uint ctx);
'@
[uint32]$ctx=0
[uint32]$inst=0
if ($owner.HasExited) {exit 1}
$rc=[Pix.Lease]::AddIPAddress([BitConverter]::ToUInt32(([ipaddress]'192.168.11.11').GetAddressBytes(),0),16777215,INDEX_ID,[ref]$ctx,[ref]$inst)
if ($rc -ne 0) {exit 2}
try { $owner.WaitForExit() }
finally { if ([Pix.Lease]::DeleteIPAddress($ctx) -ne 0) {exit 3} }
"""
LINUX = """
import os, socket, subprocess, sys
index=int(sys.argv[1])
dev=socket.if_indextoname(index)
ip=next(p for p in ('/usr/sbin/ip','/usr/bin/ip','/sbin/ip') if os.path.isfile(p))
args=['192.168.11.11/24','dev',dev]
subprocess.run([ip,'-4','addr','add',*args,'valid_lft','14400','preferred_lft','14400'],check=True)
try:
    sys.stdin.buffer.read(1)
finally:
    if socket.if_indextoname(index)==dev:
        subprocess.run([ip,'-4','addr','del',*args],check=True)
"""


def windows_script(index):
    code = WIN.replace('INDEX_ID', str(int(index)))
    return """
$ErrorActionPreference='Stop'
$code=@"
""" + code.replace('$', chr(96)+'$').replace('OWNER_ID', '$PID') + """
"@
$encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
$p=Start-Process -FilePath "$PSHOME\\powershell.exe" -WorkingDirectory $PSHOME -Verb RunAs -WindowStyle Hidden -ArgumentList "-NoProfile -NonInteractive -EncodedCommand $encoded" -PassThru
[void][Console]::ReadLine()
"""


def start(index):
    index = int(index)
    if index <= 0:
        raise ValueError('Invalid interface')
    if sys.platform == 'win32':
        ps = os.path.join(os.environ['SystemRoot'], 'System32', 'WindowsPowerShell',
                          'v1.0', 'powershell.exe')
        encoded = base64.b64encode(windows_script(index).encode('utf-16le')).decode()
        return subprocess.Popen([ps, '-NoProfile', '-NonInteractive', '-EncodedCommand', encoded],
                                creationflags=subprocess.CREATE_NO_WINDOW, stdin=subprocess.PIPE,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    env = {k: v for k, v in os.environ.items()
           if k not in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'PYTHONPATH', 'PYTHONHOME')}
    return subprocess.Popen(['/usr/bin/pkexec', '/usr/bin/python3', '-I', '-S', '-c',
                             LINUX, str(index)], cwd='/', env=env, stdin=subprocess.PIPE,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def check(adapter):
    if not configured(adapter):
        raise RuntimeError('Temporary address lost')
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as test:
        test.bind((HOST, 0))
        test.connect((DEVICE, 69))


def release(proc, adapter):
    proc.stdin.close()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        raise CleanupError('Ethernet helper timeout')
    for _ in range(50):
        if (HOST, 24) not in snapshot().get(adapter, []):
            return
        time.sleep(.2)
    raise CleanupError('Check temporary IPv4 address on Ethernet')


@contextmanager
def lease(adapter, progress):
    if configured(adapter):
        check(adapter)
        yield
        return
    proc = start(adapter[0])
    try:
        for _ in range(450):
            progress()
            if proc.poll() is not None:
                raise PermissionError('Ethernet permission denied or helper unavailable')
            if configured(adapter):
                try:
                    check(adapter)
                    break
                except OSError:
                    pass
            time.sleep(.2)
        else:
            raise TimeoutError('Ethernet address unavailable')
        yield
    finally:
        try:
            release(proc, adapter)
        except Exception as err:
            raise CleanupError(str(err)) from err
