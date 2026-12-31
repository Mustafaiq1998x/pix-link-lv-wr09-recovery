"""Desktop recovery session. No Qt or UI operations here."""
from contextlib import contextmanager, ExitStack
import ethernet
from datetime import datetime
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import time
import pixlink as px


class Cancelled(Exception):
    pass


# This fixed helper only binds a UDP socket. It receives no file paths or
# arguments from the GUI. No serial or firmware handling runs as root.
BIND_HELPER = """
import socket
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('192.168.11.11',69))
with socket.socket(fileno=1) as channel:
    socket.send_fds(channel, [b'B'], [sock.fileno()])
"""


def linux_listener():
    parent, child = socket.socketpair()
    with parent, child:
        parent.settimeout(90)
        env = os.environ.copy()
        for key in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'PYTHONPATH', 'PYTHONHOME'):
            env.pop(key, None)
        with subprocess.Popen(['/usr/bin/pkexec', '/usr/bin/python3', '-I', '-S',
                               '-c', BIND_HELPER], env=env, cwd='/',
                              stdin=subprocess.DEVNULL, stdout=child,
                              stderr=subprocess.DEVNULL) as process:
            child.close()
            try:
                data, fds, _, _ = socket.recv_fds(parent, 1, 1)
            except TimeoutError:
                process.terminate()
                raise
            if not fds:
                raise PermissionError('UDP 69')
            sock = socket.socket(fileno=fds[0])
            if data != b'B' or process.wait() or sock.getsockname() != (px.HOST, 69):
                sock.close()
                raise PermissionError('UDP 69')
            return sock


@contextmanager
def listener(authorize):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        try:
            sock.bind((px.HOST, 69))
        except PermissionError:
            if not sys.platform.startswith('linux') or not authorize():
                raise
            sock.close()
            sock = linux_listener()
        yield sock
    finally:
        sock.close()


def wait_menu(console, cancelled):
    end = time.monotonic() + 120
    text = b''
    while time.monotonic() < end:
        if cancelled():
            raise Cancelled()
        text = (text + console.port.read(console.port.in_waiting or 1))[-16384:]
        if b'Normal Mode!' in text:
            px.require(all(token in text for token in (
                b'Aug  7 2016', b'7628_MP', b'4.3.0.0', b'device id 40 15',
                b'4: Entr boot command line interface')) and
                re.search(rb'DRAM:\s+8 MB\b', text), 'Menu mismatch')
            console.write(b'4')
            console.wait(px.PROMPT, 5)
            return
    raise TimeoutError('Boot menu timeout')


def firmware():
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS) / px.FILE
    return Path(__file__).resolve().parent / 'out' / px.FILE


def run(mode, port, folder, backup, idle, status, confirm, cancelled, adapter=None):
    import serial

    def step(key, pct):
        if cancelled():
            raise Cancelled()
        status(key, pct)

    step('prepare', 2)
    if mode != 'backup':
        image = firmware()
        files = px.prepare(folder / 'pix-tftp', image if image.exists() else None)
        if mode == 'prepare':
            return 'prepared'
        if mode == 'check':
            step('match', 60)
            px.require(backup.stat().st_size == px.SIZE, 'Wrong backup length')
            px.compatible(backup.read_bytes(), files[px.FILE])
            return 'matched'
    px.require(mode in ('backup', 'recover') and port, 'Select UART')
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    target = folder / ('device-' + stamp + '.backup')
    folder.mkdir(parents=True, exist_ok=True)
    with ExitStack() as resources:
        step('serial', 7)
        with serial.Serial(port, 57600, timeout=0.1, write_timeout=3) as uart:
            console = px.Console(uart)
            if idle:
                time.sleep(0.3)
                px.require(not uart.in_waiting, 'Serial busy')
            else:
                step('power', 8)
                wait_menu(console, cancelled)
            step('reading', 10)
            data = console.capture(target, lambda n, total: step('reading', 10 + n*60//total))
            if mode == 'backup':
                return 'saved'
            step('match', 72)
            px.compatible(data, files[px.FILE])
            step('network', 74)
            resources.enter_context(ethernet.lease(adapter, lambda: step('network', 74)))
            sock = resources.enter_context(listener(lambda: confirm('permission')))
            ethernet.check(adapter)
            with px.server(files, listener=sock):
                step('ram', 78)
                console.boot(files)
                step('service', 88)
                if not confirm('flash'):
                    return 'ramonly'
                px.require(target.read_bytes() == data, 'Backup changed')
                ethernet.check(adapter)
                step('writing', 92)
                console.install()
                status('restart', 97)
                console.write(b'\r')
                console.wait(rb'CMD>\s*$', 5)
                console.write(b'reboot\r')
                reply = console.started(b'bc050000')
                px.require(b'3: System Boot system code via Flash' in reply and
                           b'TFTP from server' not in reply, 'Verify default boot')
                return 'done'
