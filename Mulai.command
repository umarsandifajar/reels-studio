#!/bin/bash
# Reels Studio - peluncur Mac. Klik dua kali file ini.
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

pause_exit() { echo; read -n 1 -s -r -p "Tekan tombol apa saja untuk menutup..."; exit 1; }

# 1) Python 3
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 belum terpasang."
  echo "Mac akan menawarkan 'Command Line Developer Tools', klik Install, tunggu selesai,"
  echo "lalu klik dua kali Mulai.command lagi."
  echo "Atau unduh dari https://www.python.org/downloads/"
  python3 --version >/dev/null 2>&1   # memicu dialog instalasi bawaan macOS
  pause_exit
fi

# 2) FFmpeg
if ! command -v ffmpeg >/dev/null 2>&1 || ! command -v ffprobe >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    echo "FFmpeg belum ada. Memasang lewat Homebrew (hanya sekali, bisa beberapa menit)..."
    brew install ffmpeg || pause_exit
  else
    echo "FFmpeg belum terpasang, dan Homebrew juga belum ada."
    echo "Pasang Homebrew dulu dengan menempel perintah dari https://brew.sh di Terminal,"
    echo "lalu jalankan:  brew install ffmpeg"
    echo "Setelah itu klik dua kali Mulai.command lagi."
    pause_exit
  fi
fi

# 3) Jalankan
python3 app.py
