"""Constants, colours and global stylesheet."""

MCAST_GRP = "224.0.0.251"
MCAST_PORT = 48899
DISC_MAGIC = b"DISC"
SEND_MAGIC = b"SEND"
ACK_OK = b"OK\x00"
ACK_REJ = b"REJ\x00"
BEACON_INT = 2.5
PEER_TIMEOUT = 15.0
CHUNK = 65536
UI_TICK = 0.05
SOCK_TIMEOUT = 30.0
MAX_CONCURRENT_TRANSFERS = 5

# Colour palette
C = {
    "bg": "#0b0b19",
    "surface": "#131325",
    "surface2": "#1b1b35",
    "border": "#28284a",
    "accent": "#6366f1",
    "accent_h": "#818cf8",
    "accent_g": "rgba(99,102,241,50)",
    "green": "#22c55e",
    "green_bg": "rgba(34,197,94,0.12)",
    "red": "#ef4444",
    "red_bg": "rgba(239,68,68,0.12)",
    "blue": "#3b82f6",
    "text": "#e2e8f0",
    "text2": "#94a3b8",
    "muted": "#475569",
}

STYLE = f"""
QMainWindow, QDialog {{ background:{C['bg']}; }}
QWidget {{ color:{C['text']}; font-family:'Segoe UI','Helvetica Neue',sans-serif; font-size:13px; }}
QToolTip {{ background:{C['surface']}; color:{C['text']}; border:1px solid {C['border']}; border-radius:6px; padding:6px 10px; }}
#sidebar {{ background:{C['surface']}; border-right:1px solid {C['border']}; }}
#sidebar QPushButton {{
    text-align:left; padding:13px 22px; border:none;
    border-left:3px solid transparent; color:{C['text2']};
    font-size:13px; background:transparent; border-radius:0;
}}
#sidebar QPushButton:hover {{ background:{C['surface2']}; color:{C['text']}; }}
#sidebar QPushButton:checked {{
    background:{C['surface2']}; border-left:3px solid {C['accent']};
    color:#fff; font-weight:600;
}}
QPushButton#primary {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 {C['accent']}, stop:1 #8b5cf6);
    color:#fff; border:none; border-radius:10px; padding:11px 28px;
    font-weight:700; font-size:13px;
}}
QPushButton#primary:hover {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 {C['accent_h']}, stop:1 #a78bfa);
}}
QPushButton#primary:pressed {{ background:{C['accent']}; }}
QPushButton#primary:disabled {{ background:{C['border']}; color:{C['muted']}; }}
QPushButton#secondary {{
    background:{C['surface']}; color:{C['text']};
    border:1px solid {C['border']}; border-radius:8px;
    padding:8px 16px; font-size:12px;
}}
QPushButton#secondary:hover {{ background:{C['surface2']}; border-color:#3d3d62; }}
QPushButton#danger {{
    background:{C['red']}; color:#fff; border:none;
    border-radius:10px; padding:11px 28px; font-weight:700;
}}
QPushButton#danger:hover {{ background:#f87171; }}
QPushButton#success {{
    background:{C['green']}; color:#fff; border:none;
    border-radius:10px; padding:11px 28px; font-weight:700;
}}
QPushButton#success:hover {{ background:#4ade80; }}
QScrollBar:vertical {{ background:transparent; width:7px; margin:0; }}
QScrollBar::handle:vertical {{ background:{C['border']}; border-radius:3px; min-height:30px; }}
QScrollBar::handle:vertical:hover {{ background:#4a4a70; }}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{ height:0; }}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {{ background:transparent; }}
QScrollBar:horizontal {{ background:transparent; height:7px; }}
QScrollBar::handle:horizontal {{ background:{C['border']}; border-radius:3px; min-width:30px; }}
QProgressBar {{ background:{C['surface']}; border:none; border-radius:4px; height:6px; text-align:center; color:transparent; }}
QProgressBar::chunk {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {C['accent']}, stop:1 {C['green']}); border-radius:4px; }}
QTextEdit {{ background:{C['surface']}; border:1px solid {C['border']}; border-radius:10px; padding:12px; font-family:'JetBrains Mono','Fira Code','Consolas',monospace; font-size:11px; color:{C['text']}; }}
QListWidget {{ background:{C['surface']}; border:1px solid {C['border']}; border-radius:10px; padding:6px; outline:none; }}
QListWidget::item {{ padding:11px 14px; border-radius:8px; margin:2px 4px; }}
QListWidget::item:hover {{ background:{C['surface2']}; }}
QListWidget::item:selected {{ background:rgba(99,102,241,0.18); color:{C['text']}; }}
QTreeWidget {{ background:{C['surface']}; border:1px solid {C['border']}; border-radius:10px; padding:6px; outline:none; alternate-background-color:{C['surface2']}; }}
QTreeWidget::item {{ padding:7px 4px; border-radius:6px; }}
QTreeWidget::item:hover {{ background:{C['surface2']}; }}
QTreeWidget::item:selected {{ background:rgba(99,102,241,0.18); }}
QHeaderView::section {{ background:{C['surface']}; color:{C['text2']}; padding:9px 12px; border:none; border-bottom:1px solid {C['border']}; font-weight:600; font-size:11px; }}
QRadioButton {{ color:{C['text2']}; spacing:8px; }}
QRadioButton::indicator {{ width:16px; height:16px; border-radius:8px; border:2px solid {C['border']}; background:transparent; }}
QRadioButton::indicator:checked {{ background:{C['accent']}; border-color:{C['accent']}; }}
"""
