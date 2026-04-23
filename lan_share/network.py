"""Network threads: multicast discovery and TCP transfer workers."""

import os
import socket
import struct
import time
import threading
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QObject, Signal, Slot

from .constants import (
    MCAST_GRP, MCAST_PORT, DISC_MAGIC, SEND_MAGIC, ACK_OK, ACK_REJ,
    BEACON_INT, PEER_TIMEOUT, CHUNK, UI_TICK, SOCK_TIMEOUT,
)
from .utils import recv_exact, safe_join, fmt_size


class Discovery(QObject):
    peers_updated = Signal(dict)   # sends full peer dict

    def __init__(self, my_name, my_ip, tcp_port, mode_getter):
        super().__init__()
        self.my_name = my_name
        self.my_ip = my_ip
        self.tcp_port = tcp_port
        self.get_mode = mode_getter   # callable returning "send" or "receive"
        self.peers = {}
        self.lock = threading.RLock()
        self.running = True
        self._mr = None
        self._ms = None

    def start(self):
        self._mr = self._mc_recv_sock()
        self._ms = self._mc_send_sock()
        threading.Thread(target=self._disc_loop, daemon=True).start()
        threading.Thread(target=self._beacon_loop, daemon=True).start()

    def stop(self):
        self.running = False
        if self._mr:
            self._mr.close()
        if self._ms:
            self._ms.close()

    def _mc_recv_sock(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("", MCAST_PORT))
        except OSError:
            s.bind(("0.0.0.0", MCAST_PORT))
        mreq = struct.pack("4sl", socket.inet_aton(MCAST_GRP), socket.INADDR_ANY)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        return s

    def _mc_send_sock(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 32)
        return s

    def _disc_loop(self):
        while self.running:
            try:
                data, addr = self._mr.recvfrom(1024)
                ip = addr[0]
                if ip == self.my_ip or not data.startswith(DISC_MAGIC):
                    continue
                off = len(DISC_MAGIC)
                nl = struct.unpack("!I", data[off:off+4])[0]; off+=4
                name = data[off:off+nl].decode("utf-8", errors="ignore"); off+=nl
                if off+2 > len(data):
                    continue
                tp = struct.unpack("!H", data[off:off+2])[0]; off+=2
                m = "unknown"
                if off < len(data):
                    mb = data[off:off+1]
                    m = "send" if mb==b"S" else "receive" if mb==b"R" else "unknown"
                with self.lock:
                    self.peers[ip] = {"name": name, "port": tp, "seen": time.time(), "mode": m}
                self.peers_updated.emit(self.peers.copy())
            except Exception:
                pass

    def _beacon_loop(self):
        while self.running:
            try:
                mode = self.get_mode()
                mb = b"R" if mode == "receive" else b"S"
                msg = (
                    DISC_MAGIC
                    + struct.pack("!I", len(self.my_name))
                    + self.my_name.encode("utf-8")
                    + struct.pack("!H", self.tcp_port)
                    + mb
                )
                self._ms.sendto(msg, (MCAST_GRP, MCAST_PORT))
            except Exception:
                pass
            time.sleep(BEACON_INT)

    def get_peers(self):
        with self.lock:
            now = time.time()
            expired = [ip for ip, p in self.peers.items() if now - p["seen"] > PEER_TIMEOUT]
            for ip in expired:
                del self.peers[ip]
            return self.peers.copy()


class TransferWorker(QObject):
    log = Signal(str)
    send_done = Signal()
    recv_done = Signal()

    def start_send(self, flist, ip, port, tw, my_name, clear_callback):
        threading.Thread(target=self._send_worker, args=(flist, ip, port, tw, my_name, clear_callback), daemon=True).start()

    def _send_worker(self, flist, ip, port, tw, my_name, clear_callback):
        n = len(flist)
        total = sum(sz for _, _, sz in flist)
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 262144)
            sock.settimeout(SOCK_TIMEOUT)
            sock.connect((ip, port))
            sock.settimeout(None)

            sock.sendall(SEND_MAGIC + struct.pack("!I", n))
            nb = my_name.encode("utf-8")
            sock.sendall(struct.pack("!I", len(nb)) + nb)
            sock.sendall(struct.pack("!Q", total))
            for _, rel, sz in flist:
                fb = rel.encode("utf-8")
                sock.sendall(struct.pack("!IQ", len(fb), sz) + fb)

            if recv_exact(sock, 3) != ACK_OK:
                raise ValueError("Rejected by receiver")

            sent_all = 0
            t0 = time.time()
            done_f = 0
            last_ui = 0.0
            for fi, (fp, rel, fsz) in enumerate(flist):
                if tw.cancelled:
                    raise Exception("Cancelled")
                fsent = 0
                ft0 = time.time()
                with open(fp, "rb") as fh:
                    while fsent < fsz:
                        if tw.cancelled:
                            raise Exception("Cancelled")
                        chunk = fh.read(CHUNK)
                        if not chunk:
                            break
                        sock.sendall(chunk)
                        fsent += len(chunk)
                        sent_all += len(chunk)
                        now = time.time()
                        if now - last_ui >= UI_TICK:
                            last_ui = now
                            fe = now - ft0
                            fsp = fsent / fe if fe else 0
                            oe = now - t0
                            osp = sent_all / oe if oe else 0
                            tw.sig_fp.emit(fi, float(fsent), float(fsz), fsp)
                            tw.sig_op.emit(float(sent_all), float(total), osp, done_f)
                done_f += 1
                tw.sig_fd.emit(fi)
                self.log.emit(f"Sent: {rel}")
            tw.sig_done.emit()
            self.log.emit(f"✅ Sent {n} file(s)")
            clear_callback()
        except Exception as exc:
            err = str(exc)
            self.log.emit(f"❌ Send failed: {err}")
            if not tw.cancelled:
                tw.sig_fail.emit(err)
        finally:
            if sock:
                try: sock.close()
                except OSError: pass

    def start_recv(self, sock, meta, tw, rx_dir):
        threading.Thread(target=self._recv_worker, args=(sock, meta, tw, rx_dir), daemon=True).start()

    def _recv_worker(self, sock, meta, tw, rx_dir):
        total = sum(s for _, s in meta)
        recv_all = 0
        t0 = time.time()
        done_f = 0
        last_ui = 0.0
        try:
            sock.settimeout(SOCK_TIMEOUT)
            for fi, (fn, fsz) in enumerate(meta):
                if tw.cancelled:
                    raise Exception("Cancelled")
                base_path = safe_join(rx_dir, fn)
                path = base_path
                counter = 1
                while os.path.exists(path):
                    from pathlib import Path
                    stem = Path(base_path).stem
                    ext = Path(base_path).suffix
                    path = str(Path(base_path).with_name(f"{stem}_{counter}{ext}"))
                    counter += 1
                os.makedirs(os.path.dirname(path), exist_ok=True)

                frecv = 0
                ft0 = time.time()
                with open(path, "wb") as fh:
                    while frecv < fsz:
                        if tw.cancelled:
                            fh.close()
                            try: os.remove(path)
                            except OSError: pass
                            raise Exception("Cancelled")
                        data = sock.recv(min(CHUNK, fsz - frecv))
                        if not data:
                            raise EOFError("Connection closed")
                        fh.write(data)
                        frecv += len(data)
                        recv_all += len(data)
                        now = time.time()
                        if now - last_ui >= UI_TICK:
                            last_ui = now
                            fe = now - ft0
                            fsp = frecv / fe if fe else 0
                            oe = now - t0
                            osp = recv_all / oe if oe else 0
                            tw.sig_fp.emit(fi, float(frecv), float(fsz), fsp)
                            tw.sig_op.emit(float(recv_all), float(total), osp, done_f)
                done_f += 1
                tw.sig_fd.emit(fi)
                self.log.emit(f"Received: {fn}")
            sock.close()
            tw.sig_done.emit()
            self.log.emit(f"✅ Received {len(meta)} file(s)")
        except Exception as exc:
            err = str(exc)
            self.log.emit(f"❌ Receive error: {err}")
            if not tw.cancelled:
                tw.sig_fail.emit(err)
            try: sock.close()
            except OSError: pass
