# LAN Share

Modern peer‑to‑peer file transfer over LAN – dark‑themed UI, real‑time progress, device discovery.

![Screenshot](screenshot.png)

## Features

- 🚀 Peer discovery via multicast
- 📤 Send files/folders with drag & drop
- 📥 Receive files with automatic folder creation
- 📊 Real‑time per‑file and global progress, speed, ETA
- 🌙 Dark, modern interface (PySide6)
- 🔒 Path traversal protection
- ⚡ Concurrent transfer handling

## Requirements

- Python 3.8+
- PySide6

## Installation

```bash
git clone https://github.com/yourname/lan-share.git
cd lan-share
pip install -r requirements.txt
python run.py
```

## Usage

1. Run the application on two or more computers on the same LAN.
2. On the sender: add files/folders, then click **Send Files** and choose a receiver.
3. On the receiver: stay on the **Receive** page – incoming transfers will prompt for acceptance.
4. Transfers appear in the **History** log.

## Building Executable (optional)

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name LANShare run.py
```

## License

MIT
