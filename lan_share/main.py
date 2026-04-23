"""Main window and application logic."""

import os
import socket
import threading
import struct
import time
from functools import partial
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QStackedWidget, QTreeWidget, QTreeWidgetItem,
    QListWidget, QTextEdit, QFileDialog, QMessageBox, QButtonGroup,
    QGraphicsOpacityEffect, QRadioButton, QSizePolicy, QSpacerItem,
)
from PySide6.QtCore import Qt, QTimer, QSequentialAnimationGroup, QPropertyAnimation, QEasingCurve, Slot
from PySide6.QtGui import QFont

from .constants import C, MAX_CONCURRENT_TRANSFERS
from .utils import local_ip, fmt_size, file_icon
from .widgets import DropZone
from .dialogs import TransferWindow, DevicePicker
from .network import Discovery, TransferWorker


class LanShare(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("LAN Share")
        self.resize(850, 640)

        self.my_name = socket.gethostname().split(".")[0]
        self.my_ip = local_ip()
        self.mode = "send"
        self.sel = []          # (full_path, rel_name, size)
        self.rx_dir = "Received"
        os.makedirs(self.rx_dir, exist_ok=True)

        # TCP server socket
        self._tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._tcp.bind(("", 0))
        self.tcp_port = self._tcp.getsockname()[1]
        self._tcp.listen(10)

        self._build_ui()

        # Discovery
        self.discovery = Discovery(self.my_name, self.my_ip, self.tcp_port, lambda: self.mode)
        self.discovery.peers_updated.connect(self._refresh_peers)
        self.discovery.start()

        # Transfer worker (for sending/receiving threads)
        self.transfer_worker = TransferWorker()
        self.transfer_worker.log.connect(self._log)

        # Thread pool for incoming connections (handled in TCP loop)
        self.executor = ThreadPoolExecutor(max_workers=MAX_CONCURRENT_TRANSFERS)

        # Start TCP accept loop
        threading.Thread(target=self._tcp_loop, daemon=True).start()

        # UI info
        self._lbl_info.setText(
            f"💻  {self.my_name}\n"
            f"🌐  {self.my_ip}:{self.tcp_port}\n"
            f"📁  ./{self.rx_dir}"
        )

        # Receive page animation
        self._rx_anim_group = None
        self._rx_icon_effect = None
        self._dot_n = 0
        self._dot_t = QTimer()
        self._dot_t.timeout.connect(self._tick_dots)
        self._stack.currentChanged.connect(self._on_stack_changed)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        rl = QHBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        # Sidebar
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(210)
        sl = QVBoxLayout(sb)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)

        logo = QLabel("  ⚡ LAN Share")
        logo.setFont(QFont("Segoe UI", 17, QFont.Bold))
        logo.setStyleSheet(f"color:{C['accent']};padding:22px 16px 18px 16px;")
        sl.addWidget(logo)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C['border']};")
        sl.addWidget(sep)
        sl.addSpacing(6)

        self._nav_grp = QButtonGroup(self)
        self._nav_grp.setExclusive(True)
        nav_items = [("📤   Send", 0), ("📥   Receive", 1), ("📡   Devices", 2), ("📋   History", 3)]
        for text, idx in nav_items:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFont(QFont("Segoe UI", 12))
            self._nav_grp.addButton(b, idx)
            sl.addWidget(b)

        sl.addStretch()
        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:{C['border']};")
        sl.addWidget(sep2)

        self._lbl_info = QLabel()
        self._lbl_info.setFont(QFont("Segoe UI", 9))
        self._lbl_info.setStyleSheet(f"color:{C['muted']};padding:14px 16px;")
        self._lbl_info.setWordWrap(True)
        sl.addWidget(self._lbl_info)
        rl.addWidget(sb)

        # Stacked content
        self._stack = QStackedWidget()
        self._stack.setStyleSheet(f"background:{C['bg']};")
        rl.addWidget(self._stack, 1)

        self._build_send_page()
        self._build_recv_page()
        self._build_devices_page()
        self._build_history_page()

        self._nav_grp.button(0).setChecked(True)
        self._nav_grp.idClicked.connect(self._on_nav)

    # ---- Send Page ----
    def _build_send_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(28, 28, 28, 20)
        lay.setSpacing(14)

        t = QLabel("Send Files")
        t.setFont(QFont("Segoe UI", 22, QFont.Bold))
        lay.addWidget(t)
        st = QLabel("Select files and send them to nearby devices")
        st.setFont(QFont("Segoe UI", 12))
        st.setStyleSheet(f"color:{C['text2']};")
        lay.addWidget(st)

        self._drop = DropZone()
        self._drop.files_dropped.connect(self._on_drop)
        lay.addWidget(self._drop)

        tb = QHBoxLayout()
        tb.setSpacing(8)
        for txt, slot in (
            ("➕  Add Files", self._add_files),
            ("📁  Add Folder", self._add_folder),
            ("✕  Remove", self._remove_sel),
            ("🗑  Clear", self.clear_files),
        ):
            b = QPushButton(txt)
            b.setObjectName("secondary")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(slot)
            tb.addWidget(b)
        tb.addStretch()
        lay.addLayout(tb)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["File", "Size", "Path"])
        self._tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self._tree.setColumnWidth(0, 300)
        self._tree.setColumnWidth(1, 100)
        self._tree.setRootIsDecorated(False)
        lay.addWidget(self._tree, 1)

        bot = QHBoxLayout()
        self._lbl_sum = QLabel("No files selected")
        self._lbl_sum.setFont(QFont("Segoe UI", 11))
        self._lbl_sum.setStyleSheet(f"color:{C['text2']};")
        bot.addWidget(self._lbl_sum)
        bot.addStretch()
        self._btn_send = QPushButton("   Send Files   ")
        self._btn_send.setObjectName("primary")
        self._btn_send.setCursor(Qt.PointingHandCursor)
        self._btn_send.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self._btn_send.setEnabled(False)
        self._btn_send.clicked.connect(self._start_send)
        bot.addWidget(self._btn_send)
        lay.addLayout(bot)
        self._stack.addWidget(pg)

    # ---- Receive Page ----
    def _build_recv_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(28, 28, 28, 20)
        lay.setAlignment(Qt.AlignCenter)

        self._rx_icon = QLabel("📥")
        self._rx_icon.setFont(QFont("Segoe UI", 60))
        self._rx_icon.setAlignment(Qt.AlignCenter)
        lay.addWidget(self._rx_icon)

        self._rx_status = QLabel("Waiting for incoming files")
        self._rx_status.setFont(QFont("Segoe UI", 16, QFont.DemiBold))
        self._rx_status.setAlignment(Qt.AlignCenter)
        self._rx_status.setStyleSheet(f"color:{C['text2']};")
        lay.addWidget(self._rx_status)

        lay.addSpacing(28)

        card = QFrame()
        card.setFixedWidth(340)
        card.setStyleSheet(f"QFrame{{background:{C['surface']};border:1px solid {C['border']};border-radius:14px;padding:22px;}} QLabel{{border:none;background:transparent;}}")
        cl = QVBoxLayout(card)
        cl.setAlignment(Qt.AlignCenter)
        self._rx_dev = QLabel()
        self._rx_dev.setFont(QFont("Segoe UI", 13, QFont.Bold))
        self._rx_dev.setAlignment(Qt.AlignCenter)
        cl.addWidget(self._rx_dev)
        self._rx_ip = QLabel()
        self._rx_ip.setFont(QFont("Segoe UI", 11))
        self._rx_ip.setStyleSheet(f"color:{C['muted']};")
        self._rx_ip.setAlignment(Qt.AlignCenter)
        cl.addWidget(self._rx_ip)

        ch = QHBoxLayout()
        ch.addStretch(); ch.addWidget(card); ch.addStretch()
        lay.addLayout(ch)
        lay.addStretch()
        self._stack.addWidget(pg)

    # ---- Devices Page ----
    def _build_devices_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(28, 28, 28, 20)
        lay.setSpacing(14)

        t = QLabel("Nearby Devices")
        t.setFont(QFont("Segoe UI", 22, QFont.Bold))
        lay.addWidget(t)

        tb = QHBoxLayout()
        rb = QPushButton("🔄  Refresh")
        rb.setObjectName("secondary")
        rb.setCursor(Qt.PointingHandCursor)
        rb.clicked.connect(self._refresh_peers_ui)
        tb.addWidget(rb)
        tb.addSpacing(20)
        self._r_all = QRadioButton("All")
        self._r_all.setChecked(True)
        self._r_all.toggled.connect(self._refresh_peers_ui)
        self._r_rcv = QRadioButton("Receivers")
        self._r_rcv.toggled.connect(self._refresh_peers_ui)
        tb.addWidget(self._r_all)
        tb.addWidget(self._r_rcv)
        tb.addStretch()
        lay.addLayout(tb)

        self._dev_list = QListWidget()
        self._dev_list.setFont(QFont("Segoe UI", 12))
        lay.addWidget(self._dev_list, 1)

        self._dev_empty = QLabel("No devices found yet.\n\nMake sure other devices are running LAN Share\non the same network.")
        self._dev_empty.setFont(QFont("Segoe UI", 12))
        self._dev_empty.setAlignment(Qt.AlignCenter)
        self._dev_empty.setStyleSheet(f"color:{C['muted']};")
        lay.addWidget(self._dev_empty)
        self._stack.addWidget(pg)

    # ---- History Page ----
    def _build_history_page(self):
        pg = QWidget()
        lay = QVBoxLayout(pg)
        lay.setContentsMargins(28, 28, 28, 20)
        lay.setSpacing(14)

        hd = QHBoxLayout()
        t = QLabel("Transfer History")
        t.setFont(QFont("Segoe UI", 22, QFont.Bold))
        hd.addWidget(t)
        hd.addStretch()
        cb = QPushButton("Clear")
        cb.setObjectName("secondary")
        cb.setCursor(Qt.PointingHandCursor)
        hd.addWidget(cb)
        lay.addLayout(hd)

        self._log_box = QTextEdit()
        self._log_box.setReadOnly(True)
        lay.addWidget(self._log_box, 1)
        cb.clicked.connect(self._log_box.clear)
        self._stack.addWidget(pg)

    # ---- Navigation ----
    def _on_nav(self, idx):
        self._stack.setCurrentIndex(idx)
        if idx == 0:
            self.mode = "send"
            self._update_send_button()
        elif idx == 1:
            self.mode = "receive"
            self._rx_dev.setText(f"💻  {self.my_name}")
            self._rx_ip.setText(f"{self.my_ip}:{self.tcp_port}")
            self._start_rx_animation()
        else:
            self._stop_rx_animation()

    def _on_stack_changed(self, idx):
        if idx == 1:
            self._dot_t.start(500)
            self._start_rx_animation()
        else:
            self._dot_t.stop()
            self._dot_n = 0
            self._rx_status.setText("Waiting for incoming files")
            self._stop_rx_animation()

    def _start_rx_animation(self):
        if self._rx_anim_group is not None:
            return
        self._rx_icon_effect = QGraphicsOpacityEffect(self._rx_icon)
        self._rx_icon.setGraphicsEffect(self._rx_icon_effect)
        self._rx_anim_group = QSequentialAnimationGroup(self)
        for sv, ev in ((1.0, 0.25), (0.25, 1.0)):
            a = QPropertyAnimation(self._rx_icon_effect, b"opacity")
            a.setDuration(1400)
            a.setStartValue(sv)
            a.setEndValue(ev)
            a.setEasingCurve(QEasingCurve.InOutSine)
            self._rx_anim_group.addAnimation(a)
        self._rx_anim_group.setLoopCount(-1)
        self._rx_anim_group.start()

    def _stop_rx_animation(self):
        if self._rx_anim_group:
            self._rx_anim_group.stop()
            self._rx_anim_group.deleteLater()
            self._rx_anim_group = None
        if self._rx_icon_effect:
            self._rx_icon.setGraphicsEffect(None)
            self._rx_icon_effect = None

    def _tick_dots(self):
        if self._stack.currentIndex() == 1:
            self._dot_n = (self._dot_n + 1) % 4
            self._rx_status.setText("Waiting for incoming files" + "·" * self._dot_n)

    # ---- File Management ----
    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Select files")
        for p in paths:
            rel = os.path.basename(p)
            if not any(full == p for full, _, _ in self.sel):
                try:
                    sz = os.path.getsize(p)
                    self.sel.append((p, rel, sz))
                except OSError:
                    pass
        self._refresh_tree()

    def _add_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Select folder")
        if not d:
            return
        rn = os.path.basename(d)
        for dp, _, fns in os.walk(d):
            for fn in fns:
                full = os.path.join(dp, fn)
                rel = os.path.join(rn, os.path.relpath(full, d))
                if not any(full == f for f, _, _ in self.sel):
                    try:
                        sz = os.path.getsize(full)
                        self.sel.append((full, rel, sz))
                    except OSError:
                        pass
        self._refresh_tree()

    def _on_drop(self, paths):
        for p in paths:
            if os.path.isdir(p):
                rn = os.path.basename(p)
                for dp, _, fns in os.walk(p):
                    for fn in fns:
                        full = os.path.join(dp, fn)
                        rel = os.path.join(rn, os.path.relpath(full, p))
                        if not any(full == f for f, _, _ in self.sel):
                            try:
                                sz = os.path.getsize(full)
                                self.sel.append((full, rel, sz))
                            except OSError:
                                pass
            elif os.path.isfile(p):
                rel = os.path.basename(p)
                if not any(p == f for f, _, _ in self.sel):
                    try:
                        sz = os.path.getsize(p)
                        self.sel.append((p, rel, sz))
                    except OSError:
                        pass
        self._refresh_tree()

    def _remove_sel(self):
        rm = {it.text(2) for it in self._tree.selectedItems()}
        self.sel = [(f, r, s) for f, r, s in self.sel if f not in rm]
        self._refresh_tree()

    @Slot()
    def clear_files(self):
        self.sel.clear()
        self._refresh_tree()

    def _refresh_tree(self):
        self._tree.clear()
        total = 0
        for fp, rel, sz in self.sel:
            total += sz
            self._tree.addTopLevelItem(QTreeWidgetItem([f"{file_icon(rel)}  {rel}", fmt_size(sz), fp]))
        n = len(self.sel)
        self._lbl_sum.setText(f"📊  {n} file(s)  ·  {fmt_size(total)}" if n else "No files selected")
        self._update_send_button()

    def _update_send_button(self):
        self._btn_send.setEnabled(len(self.sel) > 0 and self.mode != "receive")

    # ---- Peers UI ----
    @Slot()
    def _refresh_peers_ui(self):
        self._refresh_peers(self.discovery.get_peers())

    def _refresh_peers(self, peers):
        only_rx = self._r_rcv.isChecked()
        filt = [(ip, p["name"], p["port"]) for ip, p in peers.items() if (not only_rx or p["mode"] == "receive")]
        filt.sort(key=lambda x: -peers[x[0]]["seen"])
        self._dev_list.clear()
        for ip, name, _ in filt:
            mode = peers[ip]["mode"]
            ico = "📥" if mode == "receive" else "📤" if mode == "send" else "❓"
            self._dev_list.addItem(f"{ico}   {name}   ·   {ip}")
        has = bool(filt)
        self._dev_list.setVisible(has)
        self._dev_empty.setVisible(not has)

    # ---- Send Flow ----
    def _start_send(self):
        if not self.sel:
            QMessageBox.warning(self, "No Files", "Add files first.")
            return
        peers = self.discovery.get_peers()
        rxs = [(ip, p["name"], p["port"]) for ip, p in peers.items() if p["mode"] == "receive"]
        total = sum(s for _, _, s in self.sel)
        dlg = DevicePicker(self, rxs, len(self.sel), total)
        dlg.exec()
        if dlg.picked:
            ip, name, port = dlg.picked
            info = [(rel, sz) for _, rel, sz in self.sel]
            tw = TransferWindow(self, f"Sending → {name}", info, sending=True)
            tw.show()
            self.transfer_worker.start_send(self.sel[:], ip, port, tw, self.my_name, self.clear_files)

    # ---- Receive Flow (TCP server) ----
    def _tcp_loop(self):
        while True:
            try:
                s, addr = self._tcp.accept()
                self.executor.submit(self._incoming, s, addr[0])
            except OSError:
                break

    def _incoming(self, sock, sip):
        from .utils import recv_exact
        try:
            if recv_exact(sock, 4) != SEND_MAGIC:
                sock.close()
                return
            nf = struct.unpack("!I", recv_exact(sock, 4))[0]
            nl = struct.unpack("!I", recv_exact(sock, 4))[0]
            sname = recv_exact(sock, nl).decode("utf-8", errors="ignore")
            _ts = struct.unpack("!Q", recv_exact(sock, 8))[0]
            meta = []
            for _ in range(nf):
                hdr = recv_exact(sock, 12)
                fl = struct.unpack("!I", hdr[:4])[0]
                fs = struct.unpack("!Q", hdr[4:])[0]
                fn = recv_exact(sock, fl).decode("utf-8", errors="ignore")
                meta.append((fn, fs))
            # Ask user in main thread
            self._confirm_rx(sock, meta, sname, sip)
        except Exception as exc:
            self._log(f"❌ Connection error from {sip}: {exc}")
            try: sock.close()
            except OSError: pass

    @Slot(object, object, str, str)
    def _confirm_rx(self, sock, meta, sname, sip):
        total = sum(s for _, s in meta)
        preview = "\n".join(f"  • {n} ({fmt_size(s)})" for n, s in meta[:8])
        if len(meta) > 8:
            preview += f"\n  … and {len(meta) - 8} more"
        msg = f"📥  Incoming from  {sname}  ({sip})\n\n📊  {len(meta)} file(s)  ·  {fmt_size(total)}\n\n{preview}\n\nAccept?"
        if QMessageBox.question(self, "Incoming Transfer", msg, QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            sock.sendall(ACK_OK)
            tw = TransferWindow(self, f"Receiving ← {sname}", meta, sending=False)
            tw.show()
            self.transfer_worker.start_recv(sock, meta, tw, self.rx_dir)
        else:
            sock.sendall(ACK_REJ)
            sock.close()
            self._log(f"❌ Rejected from {sname}")

    # ---- Logging ----
    @Slot(str)
    def _log(self, msg):
        ts = time.strftime("%H:%M:%S")
        if "✅" in msg:
            col = C["green"]
        elif "❌" in msg:
            col = C["red"]
        elif "Sent:" in msg or "Received:" in msg:
            col = C["text2"]
        else:
            col = C["muted"]
        self._log_box.append(f'<span style="color:{C["muted"]};">[{ts}]</span> <span style="color:{col};">{msg}</span>')

    # ---- Cleanup ----
    def closeEvent(self, e):
        self.discovery.stop()
        try: self._tcp.close()
        except OSError: pass
        self.executor.shutdown(wait=False)
        self._stop_rx_animation()
        e.accept()