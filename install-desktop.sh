#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DATA/amni-ai-desktop"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor"
SRC=""
UNINSTALL=0
for a in "$@"; do
  case "$a" in
    --uninstall) UNINSTALL=1 ;;
    --build) SRC="build" ;;
    *) SRC="$a" ;;
  esac
done
if [ "$UNINSTALL" = 1 ]; then
  rm -rf "$APP" "$APPS/amni-ai-desktop.desktop"
  for s in 64 128 256 512; do rm -f "$ICONS/${s}x${s}/apps/amni-ai-desktop.png"; done
  command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
  echo "Removed the Amni-AI desktop app from $APP"
  exit 0
fi
if [ "$SRC" = "build" ] || { [ -z "$SRC" ] && [ ! -f "$DIR/amni-ai-desktop" ] && [ ! -d "$DIR/payload" ]; }; then
  HC="${HC:-$(command -v hc || true)}"
  if [ -z "$HC" ]; then echo "No prebuilt payload and no hc compiler found. Set HC=/path/to/hc or pass a payload directory."; exit 1; fi
  SRC="$(mktemp -d "${TMPDIR:-/tmp}/amni-ai-desktop-build.XXXXXX")"
  trap 'rm -rf "$SRC"' EXIT
  (cd "$DIR/helium" && "$HC" build desktop.amni -o "$SRC/amni-ai-desktop" && "$HC" build agentkit.amni -o "$SRC/amni-ai-agent")
  mkdir -p "$SRC/assets"
  cp "$DIR"/helium/desktop/assets/*.ttf "$DIR"/helium/desktop/assets/OFL-*.txt "$DIR"/helium/desktop/assets/mark-64.png "$SRC/assets/"
  cp "$DIR/helium/desktop/assets/icon-256.png" "$DIR/helium/desktop/assets/icon-512.png" "$SRC/assets/"
elif [ -z "$SRC" ]; then
  if [ -f "$DIR/amni-ai-desktop" ]; then SRC="$DIR"; else SRC="$DIR/payload"; fi
fi
if [ ! -x "$SRC/amni-ai-desktop" ] || [ ! -x "$SRC/amni-ai-agent" ]; then echo "Payload $SRC is missing amni-ai-desktop or amni-ai-agent."; exit 1; fi
mkdir -p "$APP/assets" "$APPS" "$HOME/.local/bin"
rm -rf "$APP/assets"
mkdir -p "$APP/assets"
cp "$SRC/amni-ai-desktop" "$SRC/amni-ai-agent" "$APP/"
cp -r "$SRC/assets/." "$APP/assets/"
chmod +x "$APP/amni-ai-desktop" "$APP/amni-ai-agent"
ln -sfn "$APP/amni-ai-desktop" "$HOME/.local/bin/amni-ai-desktop"
ln -sfn "$APP/amni-ai-agent" "$HOME/.local/bin/amni-ai"
for s in 64 128 256 512; do
  mkdir -p "$ICONS/${s}x${s}/apps"
  if [ -f "$SRC/assets/icon-${s}.png" ]; then cp "$SRC/assets/icon-${s}.png" "$ICONS/${s}x${s}/apps/amni-ai-desktop.png"; fi
done
cat > "$APPS/amni-ai-desktop.desktop" <<ENTRY
[Desktop Entry]
Type=Application
Name=Amni-AI
GenericName=AI agent
Comment=Local AI agent workspace by Amniscient
Exec=$APP/amni-ai-desktop
Icon=amni-ai-desktop
Terminal=false
Categories=Development;
Keywords=AI;agent;chat;helium;amnitex;vulkan;
StartupWMClass=amni-ai-desktop
StartupNotify=true
ENTRY
chmod +x "$APPS/amni-ai-desktop.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q -t "$ICONS" >/dev/null 2>&1 || true
echo "Installed the Amni-AI desktop app to $APP"
echo "Menu entry: $APPS/amni-ai-desktop.desktop"
echo "Launch it from your application menu, or run: $APP/amni-ai-desktop"
