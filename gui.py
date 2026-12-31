"""PIX-LINK Recovery desktop interface."""
import sys
import threading
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QLocale, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPainter, QPen, QColor, QPixmap
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow,
    QMessageBox, QProgressBar, QPushButton, QVBoxLayout, QWidget, QCheckBox,
    QScrollArea)
from serial.tools.list_ports import comports
import desktop_session as session
import ethernet

STRINGS = {
    'wired': ('Direct Ethernet to the repeater · automatic IPv4', 'إيثرنت متصل مباشرة بالريبيتر · عنوان تلقائي'),
    'choose': ('Choose the wired adapter', 'اختر محوّل الإيثرنت'),
    'cleanup': ('Check Ethernet. Could not verify removal of 192.168.11.11/24. Check device status before retrying.', 'تعذّر تأكيد إزالة العنوان المؤقت 192.168.11.11/24. افحص الإيثرنت وحالة الجهاز قبل المحاولة مجدداً.'),
    'title': ('Repeater recovery', 'استرجاع الريبيتر'),
    'target': ('Tested on one LV-WR09 · MT7628 · 8 MiB RAM · 2 MiB SPI',
               'مجرّب على جهاز واحد LV-WR09 بمعالج MT7628 ورام 8 ميغابايت وفلاش 2 ميغابايت'),
    'port': ('USB serial adapter', 'محوّل السيريال USB'),
    'mode': ('Task', 'المهمة'),
    'refresh': ('Rescan', 'تحديث'),
    'none': ('Select a port', 'اختر المنفذ'),
    'recover': ('Guided recovery', 'استرجاع تلقائي'),
    'backup': ('Backup only', 'نسخ احتياطي فقط'),
    'check': ('Check a saved backup', 'فحص نسخة محفوظة'),
    'prepare': ('Prepare firmware files', 'تجهيز ملفات النظام'),
    'idle': ('Already at the MT7628 # prompt', 'الجهاز متوقف عند سطر أوامر MT7628 #'),
    'where': ('Private output folder', 'مجلد الحفظ الخاص'),
    'browse': ('Change', 'تغيير'),
    'open': ('Open folder', 'فتح المجلد'),
    'ready': ('Ready to start', 'جاهز للبدء'),
    'hint': ('Connect isolated UART and Ethernet. Allow temporary Ethernet setup when prompted. Close PuTTY and Tftpd64. Keep the repeater off until prompted.',
             'وصّل السيريال المعزول وكيبل الشبكة. وافق على ضبط الإيثرنت المؤقت عند الطلب. أغلق PuTTY وTftpd64. انتظر طلب التشغيل قبل تشغيل الجهاز.'),
    'idlehint': ('Close your serial terminal. Use an isolated UART. Recovery uses temporary IPv4 and UDP 69.',
                 'أغلق برنامج السيريال واستعمل محوّلاً معزولاً. الاسترجاع يستخدم عنواناً مؤقتاً ومنفذ UDP 69.'),
    'readhint': ('Use an isolated UART. Close the serial terminal. A fresh private copy takes about 25 minutes.',
                 'استعمل سيريال معزول وأغلق برنامج الاتصال. تستغرق قراءة النسخة الخاصة حوالي 25 دقيقة.'),
    'local': ('Offline file operation. No device access.', 'فحص ملفات محلي بدون الاتصال بالجهاز.'),
    'notice': ('Never handle a live exposed board. Use a safely isolated service connection. Flashing always requires a separate confirmation.',
               'لا تلمس البورد المكشوف الموصّل بالكهرباء. استخدم اتصال صيانة معزولاً وآمناً. الكتابة الدائمة تتطلب موافقة منفصلة.'),
    'start': ('Start recovery', 'ابدأ الاسترجاع'),
    'cancel': ('Stop', 'إيقاف'),
    'network': ('Setting up temporary Ethernet and TFTP · allow system prompts', 'ضبط الإيثرنت المؤقت ونقل الملفات · وافق على طلب النظام'),
    'serial': ('Opening UART at 57600', 'فتح السيريال بسرعة 57600'),
    'power': ('Switch on the repeater now. Waiting for U-Boot…', 'شغّل الريبيتر الآن. بانتظار قائمة الإقلاع…'),
    'reading': ('Saving your private backup · about 25 min', 'حفظ النسخة الاحتياطية الخاصة · حوالي 25 دقيقة'),
    'match': ('Matching the boot region and system bytes', 'مطابقة البوتلودر وبايتات النظام'),
    'ram': ('Testing the system in RAM', 'تجربة النظام في الرام'),
    'service': ('RAM boot detected. Check network access.', 'أقلع النظام من الرام. تأكد من الاتصال بالشبكة.'),
    'writing': ('Writing the firmware. Keep power connected.', 'جارية كتابة النظام. لا تفصل الكهرباء.'),
    'restart': ('Checking independent flash boot', 'التحقق من الإقلاع المستقل من الفلاش'),
    'done': ('Flash boot verified. Check Wi-Fi and 192.168.1.254.', 'نجح الإقلاع من الفلاش. تحقق من الواي فاي وصفحة 192.168.1.254.'),
    'matched': ('Backup matches the documented recovery case.', 'النسخة تطابق حالة الاسترجاع الموثّقة.'),
    'saved': ('Private backup saved. Keep it off public sites.', 'تم حفظ نسخة خاصة. لا تنشرها على الإنترنت.'),
    'prepared': ('Both files verified and saved in pix-tftp.', 'تم فحص الملفين وحفظهما بمجلد pix-tftp.'),
    'ramonly': ('RAM trial finished. No flash command sent.', 'انتهت تجربة الرام بدون إرسال أمر تفليش.'),
    'cancelled': ('Stopped before flash.', 'توقف العمل قبل التفليش.'),
    'permission': ('Linux needs permission to bind UDP 69. Allow a temporary system Python helper to open this socket only?',
                   'يحتاج لينكس صلاحية فتح منفذ UDP 69. تسمح لمساعد Python مؤقت بفتح منفذ الشبكة فقط؟'),
    'flash': ('Did you verify the repeater’s Wi-Fi or management page? Leave Ethernet connected. Flashing permanently erases and replaces the system. Keep power connected. If unsure, finish the RAM test only.',
              'تأكدت من شبكة الريبيتر أو صفحة الإدارة؟ أبقِ كيبل الإيثرنت موصولاً. التفليش يمسح النظام ويستبدله بشكل دائم. لا تفصل الكهرباء. إذا مو متأكد، اكتفِ بتجربة الرام.'),
    'approve': ('Verified · Flash system', 'تأكدت، اكتب النظام'),
    'allow': ('Allow', 'سماح'),
    'decline': ('Finish RAM test only', 'اكتفِ بتجربة الرام'),
    'no': ('Cancel', 'إلغاء'),
    'wait': ('Wait until this step finishes.', 'انتظر انتهاء المرحلة الحالية.'),
    'failed': ('Stopped. Review the details below.', 'توقف العمل. راجع التفاصيل أدناه.'),
    'danger': ('Write status uncertain. Keep power connected and check UART.', 'حالة الكتابة غير مؤكدة. لا تفصل الكهرباء وتحقق من السيريال.'),
    'help': ('Recovery guide', 'دليل الاسترجاع'),
    'neterr': ('Check 192.168.11.11/24, UDP 69 and permissions.', 'تحقق من عنوان 192.168.11.11/24 ومنفذ UDP 69 والصلاحيات.'),
    'serialerr': ('Check the port, close other terminals, and verify the boot menu.', 'تحقق من المنفذ وقائمة الإقلاع وأغلق برامج السيريال الأخرى.'),
    'mismatch': ('Compatibility check failed. Do not flash.', 'فشل فحص التوافق. لا تفلش الجهاز.'),
    'booterr': ('RAM test failed. Check Ethernet, UDP and UART.', 'فشلت تجربة الرام. تحقق من كيبل الشبكة وUDP والسيريال.'),
}


def icon():
    image = QPixmap(64, 64)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor('#087665'))
    painter.drawRoundedRect(0, 0, 64, 64, 15, 15)
    painter.setPen(QPen(QColor('white'), 4, Qt.SolidLine, Qt.RoundCap))
    for r in (12, 22):
        painter.drawArc(32-r, 36-r, r*2, r*2, 45*16, 90*16)
    painter.drawPoint(32, 34)
    painter.drawLine(16, 46, 48, 46)
    painter.end()
    return QIcon(image)


class Worker(QThread):
    update = Signal(str, int)
    ask = Signal(str)

    def __init__(self, args, adapter):
        super().__init__()
        self.adapter = adapter
        self.args = args
        self.answer = False
        self.reply = threading.Event()
        self.result, self.error = 'failed', ''

    def confirm(self, key):
        self.reply.clear()
        self.ask.emit(key)
        self.reply.wait()
        return self.answer

    def run(self):
        try:
            self.result = session.run(*self.args, self.update.emit, self.confirm,
                                      self.isInterruptionRequested, self.adapter)
        except ethernet.CleanupError as exc:
            self.result = 'cleanup'
            self.error = str(exc)
        except session.Cancelled:
            self.result = 'cancelled'
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__


STYLE = """
QWidget {font-family: "Segoe UI","Noto Sans Arabic","DejaVu Sans"; font-size: 14px;
 color: #16344a; background: #f2f6f9}
QScrollArea {border:none}
QLabel, QCheckBox {background:transparent}
QLabel#eyebrow {color:#087665;font-size:13px;font-weight:bold}
QLabel#title {font-size:28px;font-weight:bold}
QLabel#muted {color:#496578;font-size:13px}
QLabel#status {font-weight:bold;font-size:16px}
QLabel#error {color:#a23628}
QLabel#notice {color:#754109;background:#fff4dc;border-radius:9px;padding:10px}
QFrame#card {background:white;border:1px solid #d4e2eb;border-radius:14px}
QPushButton, QComboBox {background:white;border:1px solid #bfd0dc;border-radius:8px;
 padding:8px 12px;min-height:22px}
QPushButton:hover,QComboBox:hover {border-color:#087665;background:#effbf7}
QPushButton:disabled,QComboBox:disabled {background:#edf1f4;color:#8498a4}
QPushButton#primary {background:#087665;color:white;font-weight:bold;border:none;min-height:32px}
QPushButton#primary:hover {background:#095d52}
QPushButton#primary:disabled {background:#a1b6b9}
QProgressBar {background:#dbe7ed;border:none;border-radius:5px;max-height:10px}
QProgressBar::chunk {background:#0c9781;border-radius:5px}
"""


class Window(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PIX-LINK  /  LV-WR09")
        self.setWindowIcon(icon())
        self.resize(740, 850)
        self.setMinimumSize(480, 480)
        self.ar = QLocale.system().language() == QLocale.Arabic
        self.path = Path.home() / 'PIX-Link-Recovery'
        self.job = None
        self.phase = 'ready'
        self.labels = []
        scroll = QScrollArea()
        self.setCentralWidget(scroll)
        page = QWidget()
        scroll.setWidget(page)
        scroll.setWidgetResizable(True)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(26, 20, 26, 20)
        layout.setSpacing(12)

        def row(parent):
            box = QHBoxLayout()
            parent.addLayout(box)
            return box

        def label(key='', style='muted'):
            w = QLabel()
            w.setObjectName(style)
            w.setTextFormat(Qt.PlainText)
            w.setWordWrap(True)
            if key:
                self.labels.append((w, key))
            return w

        def button(key, fn):
            w = QPushButton()
            w.clicked.connect(fn)
            if key:
                self.labels.append((w, key))
            return w

        head = row(layout)
        brand = label('', 'eyebrow')
        brand.setText('PIX-LINK   /   LV-WR09     •     v1.3.0')
        head.addWidget(brand, 1)
        self.lang = button('', self.switch)
        head.addWidget(self.lang)
        layout.addWidget(label('title', 'title'))
        layout.addWidget(label('target'))
        card = QFrame()
        card.setObjectName('card')
        layout.addWidget(card)
        body = QVBoxLayout(card)
        body.setContentsMargins(18, 16, 18, 16)
        body.setSpacing(10)
        body.addWidget(label('mode'))
        self.mode = QComboBox()
        for key in ('recover', 'prepare', 'check', 'backup'):
            self.mode.addItem('', key)
        body.addWidget(self.mode)
        self.portlabel = label('port')
        body.addWidget(self.portlabel)
        ports = row(body)
        self.port = QComboBox()
        self.port.setLayoutDirection(Qt.LeftToRight)
        self.port.setMinimumContentsLength(14)
        self.port.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        ports.addWidget(self.port, 1)
        self.refresh = button('refresh', self.scan)
        ports.addWidget(self.refresh)
        self.wired = label('wired')
        body.addWidget(self.wired)
        self.nic = QComboBox()
        self.nic.setLayoutDirection(Qt.LeftToRight)
        self.nic.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        body.addWidget(self.nic)
        self.nic.currentIndexChanged.connect(self.controls)
        self.idle = QCheckBox()
        self.labels.append((self.idle, 'idle'))
        body.addWidget(self.idle)
        body.addWidget(label('where'))
        paths = row(body)
        self.folder = label()
        self.folder.setLayoutDirection(Qt.LeftToRight)
        self.folder.setText(str(self.path))
        paths.addWidget(self.folder, 1)
        self.browse = button('browse', self.change_folder)
        paths.addWidget(self.browse)
        self.hint = label()
        body.addWidget(self.hint)
        layout.addWidget(label('notice', 'notice'))
        line = row(layout)
        self.status = label('', 'status')
        line.addWidget(self.status, 1)
        self.percent = QLabel('0%')
        line.addWidget(self.percent)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(10)
        layout.addWidget(self.bar)
        self.error = label('', 'error')
        self.error.hide()
        layout.addWidget(self.error)
        actions = row(layout)
        self.start = button('', self.launch)
        self.start.setObjectName('primary')
        actions.addWidget(self.start, 1)
        self.stop = button('cancel', self.cancel)
        self.stop.hide()
        actions.addWidget(self.stop)
        foot = row(layout)
        foot.addWidget(button('help', self.guide))
        foot.addStretch()
        foot.addWidget(button('open', self.open_folder))
        layout.addStretch()
        self.port.currentIndexChanged.connect(self.controls)
        self.mode.currentIndexChanged.connect(self.controls)
        self.idle.toggled.connect(self.controls)
        self.translate()
        self.scan()

    def trkey(self, key):
        return STRINGS[key][int(self.ar)]

    def translate(self):
        self.setLayoutDirection(Qt.RightToLeft if self.ar else Qt.LeftToRight)
        self.lang.setText('English' if self.ar else 'العربية')
        for widget, key in self.labels:
            widget.setText(self.trkey(key))
        for i in range(self.mode.count()):
            self.mode.setItemText(i, self.trkey(self.mode.itemData(i)))
        if self.port.count():
            self.port.setItemText(0, self.trkey('none'))
        if self.nic.count():
            self.nic.setItemText(0, self.trkey('choose'))
        self.status.setText(self.trkey(self.phase))
        self.controls()

    def switch(self):
        self.ar = not self.ar
        self.translate()

    def controls(self):
        mode = self.mode.currentData()
        live = mode in ('recover', 'backup')
        self.nic.setVisible(mode == 'recover')
        self.wired.setVisible(mode == 'recover')
        for w in (self.portlabel, self.port, self.refresh, self.idle):
            w.setVisible(live)
        hint = 'local' if not live else 'idlehint' if self.idle.isChecked() else 'hint'
        if mode == 'backup' and not self.idle.isChecked():
            hint = 'readhint'
        self.hint.setText(self.trkey(hint))
        self.start.setText(self.trkey('start' if mode == 'recover' else mode))
        self.start.setEnabled(not self.job and (not live or bool(self.port.currentData()))
                              and (mode != 'recover' or bool(self.nic.currentData())))

    def scan(self):
        previous = self.nic.currentData()
        self.nic.clear()
        self.nic.addItem(self.trkey('choose'))
        for name, adapter in ethernet.choices():
            self.nic.addItem(name, adapter)
            if previous == adapter:
                self.nic.setCurrentIndex(self.nic.count()-1)
        if self.nic.count() == 2 and previous is None:
            self.nic.setCurrentIndex(1)
        old = self.port.currentData()
        self.port.clear()
        self.port.addItem(self.trkey('none'), '')
        for p in sorted(comports()):
            self.port.addItem(f'{p.device}   {p.description}', p.device)
        self.port.setCurrentIndex(max(0, self.port.findData(old or '')))
        self.controls()

    def open_folder(self):
        self.path.mkdir(exist_ok=True, parents=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.path)))

    def guide(self):
        name = 'README.ar.md' if self.ar else 'README.md'
        QDesktopServices.openUrl(QUrl('https://github.com/Mustafaiq1998x/pix-link-lv-wr09-recovery/blob/main/' + name))

    def change_folder(self):
        selected = QFileDialog.getExistingDirectory(self, self.trkey('where'), str(self.path))
        if selected:
            self.path = Path(selected)
            self.folder.setText(selected)

    def launch(self):
        if self.job:
            return
        backup = None
        mode = self.mode.currentData()
        if mode == 'check':
            value, _ = QFileDialog.getOpenFileName(self, self.trkey('check'), str(self.path))
            if not value:
                return
            backup = Path(value)
        self.error.hide()
        self.job = Worker((mode, self.port.currentData(), self.path, backup, self.idle.isChecked()),
                          self.nic.currentData())
        self.busy(True)
        self.progress('ready', 0)
        self.job.update.connect(self.progress)
        self.job.ask.connect(self.confirm)
        self.job.finished.connect(self.finished)
        self.job.start()

    def progress(self, key, pct):
        self.phase = key
        self.status.setText(self.trkey(key))
        self.percent.setText(f'{pct}%')
        self.bar.setValue(pct)
        self.stop.setEnabled(key not in ('ram', 'service', 'writing', 'restart'))

    def busy(self, active):
        for widget in (self.mode, self.port, self.nic, self.refresh, self.browse, self.idle, self.lang):
            widget.setEnabled(not active)
        self.stop.setVisible(active)
        self.controls()

    def cancel(self):
        if self.job and self.stop.isEnabled():
            self.job.requestInterruption()
            self.stop.setEnabled(False)

    def confirm(self, key):
        dialog = QMessageBox(self)
        dialog.setWindowTitle(self.trkey('title'))
        dialog.setText(self.trkey(key))
        dialog.setIcon(QMessageBox.Warning if key == 'flash' else QMessageBox.Question)
        yes = dialog.addButton(self.trkey('approve' if key == 'flash' else 'allow'), QMessageBox.AcceptRole)
        no = dialog.addButton(self.trkey('decline' if key == 'flash' else 'no'), QMessageBox.RejectRole)
        dialog.setDefaultButton(no)
        dialog.setEscapeButton(no)
        dialog.exec()
        self.job.answer = dialog.clickedButton() == yes
        self.job.reply.set()

    def finished(self):
        job, self.job = self.job, None
        result = job.result
        if job.error:
            hints = {'network': 'neterr', 'power': 'serialerr', 'serial': 'serialerr',
                     'match': 'mismatch', 'ram': 'booterr'}
            if result == 'cleanup':
                hints = {}
            elif self.phase in ('writing', 'restart'):
                result = 'danger'
            self.error.setText(self.trkey(hints.get(self.phase, result)) + '\n' + job.error)
            self.error.show()
        self.progress(result, self.bar.value() if result in ('failed', 'danger', 'cancelled', 'cleanup') else 100)
        self.busy(False)
        job.deleteLater()

    def closeEvent(self, event):
        if self.job:
            event.ignore()
            QMessageBox.information(self, self.trkey('title'), self.trkey('wait'))
        else:
            event.accept()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    window = Window()
    if '--smoke-test' in sys.argv:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            window.switch()
            window.switch()
            session.run('prepare', None, Path(folder), None, False,
                        lambda *args: None, lambda key: False, lambda: False)
            window.show()
            app.processEvents()
            if window.grab().isNull():
                raise RuntimeError('Missing window')
    else:
        window.show()
        sys.exit(app.exec())
