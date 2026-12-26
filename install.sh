#!/bin/sh
# Optional. Copies two files, so that you can type ten-second-burglar in every folder. It downloads nothing.
#     ./install.sh            copy
#     ./install.sh --remove   delete both again
set -eu
BIN="$HOME/.local/bin/ten-second-burglar"
SHARE="$HOME/.local/share/ten-second-burglar"
FROM=$(cd "$(dirname "$0")" && pwd -P)
stop() { printf '\n  %s\n\n' "$1" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || stop "Please run this as yourself, without sudo."
if [ -e "$BIN" ] && ! head -n 2 "$BIN" | grep -q '^# ten-second-burglar'; then
  stop "~/.local/bin/ten-second-burglar exists and is not ours. Nothing was changed."
fi
if [ -e "$SHARE/burglar.py" ] && ! head -n 2 "$SHARE/burglar.py" | grep -q '^"""ten-second-burglar'; then
  stop "~/.local/share/ten-second-burglar/burglar.py exists and is not ours. Nothing was changed."
fi
case "${1:-}" in
  --remove)
    rm -f "$BIN" "$SHARE/burglar.py"
    for folder in "$SHARE" "$HOME/.local/share" "$HOME/.local/bin" "$HOME/.local"; do
      rmdir "$folder" 2>/dev/null || true   # rmdir deletes only empty folders
    done
    printf '\n  Removed.\n\n' ;;
  "")
    [ -f "$FROM/burglar.py" ] && [ -f "$FROM/ten-second-burglar" ] || stop "burglar.py must lie next to this script."
    mkdir -p "$HOME/.local/bin" "$SHARE"
    cp "$FROM/burglar.py" "$SHARE/burglar.py"
    cp "$FROM/ten-second-burglar" "$BIN"
    chmod 755 "$BIN"
    printf '\n  Copied:  ~/.local/bin/ten-second-burglar\n           ~/.local/share/ten-second-burglar/burglar.py\n  Remove:  ./install.sh --remove\n\n'
    case ":$PATH:" in *":$HOME/.local/bin:"*) ;; *) printf '  Start it with ~/.local/bin/ten-second-burglar\n\n' ;; esac ;;
  *) stop "Use ./install.sh or ./install.sh --remove" ;;
esac
