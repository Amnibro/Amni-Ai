#!/usr/bin/env bash
set -e
d=$(cd "$(dirname "$0")" && pwd);i=$HOME/.local/share/icons/hicolor/512x512/apps
mkdir -p "$HOME/.config/systemd/user" "$HOME/.local/bin" "$HOME/.local/share/applications" "$i"
cp "$d/ami-chat.service" "$HOME/.config/systemd/user/"
cp "$d/ami-desktop" "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/ami-desktop"
cp "$d/ami-ban" "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/ami-ban"
python3 -c "import sys;from PIL import Image;Image.open(sys.argv[1]).convert('RGBA').resize((512,512)).save(sys.argv[2])" "$d/../../assets/ami-icon.png" "$i/ami.png" 2>/dev/null || cp "$d/../../assets/ami-icon.png" "$i/ami.png"
sed "s|@HOME@|$HOME|g" "$d/Ami.desktop" > "$HOME/.local/share/applications/Ami.desktop"
systemctl --user daemon-reload
systemctl --user enable --now ami-chat
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
