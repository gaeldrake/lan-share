"""Helper functions: formatting, networking, security."""

import socket
import struct
import os
from pathlib import Path

from .constants import MCAST_GRP, MCAST_PORT, SOCK_TIMEOUT


def recv_exact(sock, n, timeout=SOCK_TIMEOUT):
    sock.settimeout(timeout)
    buf = bytearray()
    while len(buf) < n:
        try:
            chunk = sock.recv(n - len(buf))
        except socket.timeout:
            raise ConnectionError(f"Timeout receiving {n} bytes")
        if not chunk:
            raise EOFError(f"Connection closed ({len(buf)}/{n} bytes)")
        buf.extend(chunk)
    sock.settimeout(None)
    return bytes(buf)


def fmt_size(s):
    for u in ("B", "KB", "MB", "GB", "TB"):
        if s < 1024:
            return f"{s:.1f} {u}" if s != int(s) else f"{int(s)} {u}"
        s /= 1024
    return f"{s:.2f} PB"


def file_icon(name):
    ext = os.path.splitext(name)[1].lower()
    m = {
        ".jpg": "🖼", ".jpeg": "🖼", ".png": "🖼", ".gif": "🖼",
        ".bmp": "🖼", ".svg": "🖼", ".webp": "🖼",
        ".mp4": "🎬", ".mkv": "🎬", ".avi": "🎬", ".mov": "🎬",
        ".mp3": "🎵", ".wav": "🎵", ".flac": "🎵", ".aac": "🎵",
        ".zip": "📦", ".rar": "📦", ".7z": "📦", ".tar": "📦", ".gz": "📦",
        ".pdf": "📕", ".doc": "📄", ".docx": "📄", ".txt": "📝",
        ".xls": "📊", ".xlsx": "📊", ".csv": "📊",
        ".py": "🐍", ".js": "💛", ".html": "🌐", ".css": "🎨",
        ".exe": "⚙️", ".msi": "⚙️",
    }
    return m.get(ext, "📄")


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.254.254.254", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return socket.gethostbyname(socket.gethostname())


def safe_join(base, sub):
    base = os.path.realpath(base)
    target = os.path.realpath(os.path.join(base, sub))
    if not target.startswith(base):
        raise ValueError("Path traversal detected")
    return target


def mc_recv_sock():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("", MCAST_PORT))
    except OSError:
        s.bind(("0.0.0.0", MCAST_PORT))
    mreq = struct.pack("4sl", socket.inet_aton(MCAST_GRP), socket.INADDR_ANY)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
    return s


def mc_send_sock():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 32)
    return s
