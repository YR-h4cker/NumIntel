#!/bin/sh
# Installs NumIntel as the 'numintel' command for your user (no sudo needed)
set -e
cd "$(dirname "$0")"
mkdir -p "$HOME/.local/bin"
install -m 755 NumIntel.py "$HOME/.local/bin/numintel"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) echo "Installed. Run: numintel" ;;
  *)
    case "$SHELL" in *zsh) rc="$HOME/.zshrc" ;; *) rc="$HOME/.bashrc" ;; esac
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$rc"
    echo "Installed. Open a new terminal, then run: numintel" ;;
esac
