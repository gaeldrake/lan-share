"""Transfer progress and device picker dialogs."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QProgressBar, QListWidget,
    QMessageBox, QWidget, QSizePolicy,
)
from PySide6.QtCore import Qt, Signal, Slot, QTimer
from PySide6.QtGui import QFont   # <-- ajout

from .constants import C
from .utils import fmt_size, file_icon
from .widgets import CircularProgress

class TransferWindow(QDialog):
    sig_fp = Signal(int, float, float, float)   # file idx, done, total, speed
    sig_op = Signal(float, float, float, int)   # overall done, total, speed, n_done
    sig_fd = Signal(int)                        # file complete idx
    sig_done = Signal()
    sig_fail = Signal(str)

    def __init__(self, parent, title, files_info, sending=True):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(530, 640)
        self.files_info = files_info
        self.sending = sending
        self.total_bytes = sum(s for _, s in files_info)
        self.t0 = time.time()
        self.cancelled = False
        self.completed = False
        self._build()
        self.sig_fp.connect(self._on_fp)
        self.sig_op.connect(self._on_op)
        self.sig_fd.connect(self._on_fd)
        self.sig_done.connect(self._on_done)
        self.sig_fail.connect(self._on_fail)

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 14)
        root.setSpacing(0)

        col = C["accent"] if self.sending else C["blue"]
        ico = "📤" if self.sending else "📥"
        verb = "Sending" if self.sending else "Receiving"

        hdr = QLabel(f"  {ico}  {verb} {len(self.files_info)} file(s)")
        hdr.setAlignment(Qt.AlignCenter)
        hdr.setFont(QFont("Segoe UI", 14, QFont.Bold))
        hdr.setStyleSheet(
            f"background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {col},stop:1 #8b5cf6); color:#fff; padding:18px;"
        )
        root.addWidget(hdr)

        body = QWidget()
        body.setStyleSheet(f"background:{C['bg']};")
        bl = QVBoxLayout(body)
        bl.setSpacing(14)
        bl.setContentsMargins(22, 18, 22, 8)

        gh = QHBoxLayout()
        self.gauge = CircularProgress(170)
        gh.addStretch(); gh.addWidget(self.gauge); gh.addStretch()
        bl.addLayout(gh)

        card = QFrame()
        card.setStyleSheet(
            f"QFrame{{background:{C['surface']};border:1px solid {C['border']};"
            f"border-radius:12px;}} QLabel{{border:none;background:transparent;}}"
        )
        cg = QGridLayout(card)
        cg.setContentsMargins(20, 14, 20, 14)
        cg.setHorizontalSpacing(14)
        cg.setVerticalSpacing(6)
        bf = QFont("Segoe UI", 10, QFont.Bold)

        def _add(row, label, attr, color=None):
            lb = QLabel(label)
            lb.setFont(bf)
            lb.setStyleSheet(f"color:{C['muted']};")
            cg.addWidget(lb, row, 0, Qt.AlignRight)
            vl = QLabel("—")
            vl.setFont(QFont("Segoe UI", 10))
            if color:
                vl.setStyleSheet(f"color:{color};")
            cg.addWidget(vl, row, 1)
            setattr(self, attr, vl)

        _add(0, "Progress", "lbl_prog")
        _add(1, "Speed", "lbl_speed", C["green"])
        _add(2, "Time left", "lbl_eta")
        _add(3, "Files", "lbl_files")
        bl.addWidget(card)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setStyleSheet(
            f"QScrollArea{{background:transparent;border:1px solid {C['border']};"
            f"border-radius:10px;}}"
        )
        fc = QWidget()
        fc.setStyleSheet(f"background:{C['surface']};")
        self._fl = QVBoxLayout(fc)
        self._fl.setAlignment(Qt.AlignTop)
        self._fl.setSpacing(3)
        self._fl.setContentsMargins(6, 6, 6, 6)
        self.fw = []
        for fn, fs in self.files_info:
            self._add_row(fn, fs)
        sa.setWidget(fc)
        bl.addWidget(sa, 1)

        root.addWidget(body, 1)

        bh = QHBoxLayout()
        bh.setContentsMargins(22, 0, 22, 0)
        self.btn = QPushButton("Cancel")
        self.btn.setObjectName("danger")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setFont(QFont("Segoe UI", 11, QFont.Bold))
        self.btn.setMinimumWidth(160)
        self.btn.clicked.connect(self._cancel)
        bh.addStretch(); bh.addWidget(self.btn); bh.addStretch()
        root.addLayout(bh)

    def _add_row(self, fn, fs):
        f = QFrame()
        f.setStyleSheet(
            f"QFrame{{background:{C['surface']};border-radius:8px;padding:6px;}}"
            f"QLabel{{border:none;background:transparent;}}"
        )
        hl = QHBoxLayout(f)
        hl.setContentsMargins(8, 6, 8, 6)
        st = QLabel("⏳")
        st.setFont(QFont("Segoe UI", 13))
        hl.addWidget(st)
        vw = QWidget()
        vl = QVBoxLayout(vw)
        vl.setContentsMargins(6, 0, 0, 0)
        vl.setSpacing(3)
        short = fn if len(fn) <= 38 else fn[:35] + "…"
        nm = QLabel(f"{file_icon(fn)}  {short}")
        nm.setFont(QFont("Segoe UI", 10))
        vl.addWidget(nm)
        bar = QProgressBar()
        bar.setRange(0, 1000)
        bar.setValue(0)
        bar.setFixedHeight(6)
        vl.addWidget(bar)
        det = QLabel(f"0 % · {fmt_size(fs)}")
        det.setFont(QFont("Segoe UI", 9))
        det.setStyleSheet(f"color:{C['muted']};")
        vl.addWidget(det)
        hl.addWidget(vw, 1)
        self._fl.addWidget(f)
        self.fw.append(dict(frame=f, st=st, bar=bar, det=det, sz=fs, nm=fn))

    @Slot(int, float, float, float)
    def _on_fp(self, i, done, total, speed):
        if i >= len(self.fw) or self.cancelled:
            return
        w = self.fw[i]
        pct = done / total * 100 if total else 0
        w["bar"].setValue(int(pct * 10))
        w["det"].setText(f"{pct:.1f} % · {fmt_size(int(total))} · {fmt_size(int(speed))}/s")
        w["st"].setText("📤" if self.sending else "📥")

    @Slot(float, float, float, int)
    def _on_op(self, done, total, speed, nd):
        if self.cancelled:
            return
        pct = done / total * 100 if total else 0
        self.gauge.set_progress(pct)
        self.lbl_prog.setText(f"{fmt_size(int(done))}  /  {fmt_size(int(total))}")
        self.lbl_speed.setText(f"{fmt_size(int(speed))}/s")
        self.lbl_files.setText(f"{nd} / {len(self.files_info)}")
        if speed > 0:
            eta = (total - done) / speed
            if eta < 60:
                self.lbl_eta.setText(f"{int(eta)}s")
            elif eta < 3600:
                m, s = divmod(int(eta), 60)
                self.lbl_eta.setText(f"{m}m {s}s")
            else:
                h, r = divmod(int(eta), 3600)
                self.lbl_eta.setText(f"{h}h {r // 60}m")

    @Slot(int)
    def _on_fd(self, i):
        if i >= len(self.fw):
            return
        w = self.fw[i]
        w["bar"].setValue(1000)
        w["st"].setText("✅")
        w["det"].setText(f"Complete · {fmt_size(w['sz'])}")
        w["det"].setStyleSheet(f"color:{C['green']};")
        w["frame"].setStyleSheet(
            f"QFrame{{background:rgba(34,197,94,0.08);border-radius:8px;padding:6px;}}"
            f"QLabel{{border:none;background:transparent;}}"
        )

    @Slot()
    def _on_done(self):
        self.completed = True
        self.gauge.set_progress(100)
        self.btn.setText("✓  Close")
        self.btn.setObjectName("success")
        self.btn.setStyle(self.btn.style())
        self.btn.clicked.disconnect()
        self.btn.clicked.connect(self.accept)
        self.lbl_eta.setText("Done!")
        el = time.time() - self.t0
        avg = self.total_bytes / el if el else 0
        v = "sent" if self.sending else "received"
        QMessageBox.information(
            self, "Transfer Complete",
            f"Successfully {v} {len(self.files_info)} file(s)!\n\n"
            f"Total: {fmt_size(self.total_bytes)}\n"
            f"Time: {el:.1f}s\n"
            f"Avg speed: {fmt_size(int(avg))}/s",
        )

    @Slot(str)
    def _on_fail(self, err):
        if not self.cancelled:
            QMessageBox.critical(self, "Transfer Failed", err)
        self.reject()

    def _cancel(self):
        if self.completed:
            self.accept()
            return
        if QMessageBox.question(
            self, "Cancel", "Cancel this transfer?",
            QMessageBox.Yes | QMessageBox.No,
        ) == QMessageBox.Yes:
            self.cancelled = True
            self.reject()

    def closeEvent(self, e):
        if self.completed or self.cancelled:
            e.accept()
        else:
            e.ignore()
            self._cancel()


class DevicePicker(QDialog):
    def __init__(self, parent, devices, n_files, total_size):
        super().__init__(parent)
        self.setWindowTitle("Select Receiver")
        self.resize(420, 380)
        self.devices = devices
        self.picked = None
        self._build(n_files, total_size)

    def _build(self, nf, ts):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 14)

        hdr = QLabel(f"  📤  Send {nf} file(s)  ·  {fmt_size(ts)}")
        hdr.setAlignment(Qt.AlignCenter)
        hdr.setFont(QFont("Segoe UI", 13, QFont.Bold))
        hdr.setStyleSheet(
            f"background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            f"stop:0 {C['accent']},stop:1 #8b5cf6); color:#fff; padding:16px;"
        )
        lay.addWidget(hdr)

        body = QWidget()
        bl = QVBoxLayout(body)
        bl.setContentsMargins(18, 14, 18, 8)

        if not self.devices:
            lb = QLabel(
                "No receivers found.\n\n"
                "Make sure the other device\nis in Receive mode."
            )
            lb.setAlignment(Qt.AlignCenter)
            lb.setFont(QFont("Segoe UI", 11))
            lb.setStyleSheet(f"color:{C['muted']};")
            bl.addWidget(lb, 1)
        else:
            self.lw = QListWidget()
            self.lw.setFont(QFont("Segoe UI", 12))
            for ip, name, _ in self.devices:
                self.lw.addItem(f"📱  {name}   ·   {ip}")
            self.lw.itemDoubleClicked.connect(self._pick)
            bl.addWidget(self.lw, 1)

        lay.addWidget(body, 1)

        bh = QHBoxLayout()
        bh.setContentsMargins(18, 0, 18, 0)
        bh.addStretch()
        if self.devices:
            sb = QPushButton("Send")
            sb.setObjectName("primary")
            sb.setCursor(Qt.PointingHandCursor)
            sb.clicked.connect(self._pick)
            bh.addWidget(sb)
        cb = QPushButton("Cancel")
        cb.setObjectName("secondary")
        cb.clicked.connect(self.reject)
        bh.addWidget(cb)
        bh.addStretch()
        lay.addLayout(bh)

    def _pick(self):
        if not hasattr(self, "lw"):
            return
        r = self.lw.currentRow()
        if r >= 0:
            self.picked = self.devices[r]
            self.accept()
        else:
            QMessageBox.warning(self, "Select", "Pick a device first.")
