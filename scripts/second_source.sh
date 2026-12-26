#!/bin/bash
# Compare the counts of ten-second-burglar with ssh-keygen, find and grep on this Mac.
# It runs OUTSIDE the sandbox, because it starts other programs. It prints counts only, never a value or a file name.
#
#     bash scripts/second_source.sh
set -eu
cd "$(dirname "$0")/.."
ours=$(./ten-second-burglar --real --json)
get() { printf '%s' "$ours" | /usr/bin/tr -d ' \n' | /usr/bin/sed -E "s/.*\"$1\":\{\"open\":([0-9]+),\"passphrase\":([0-9]+).*/\\$2/"; }
row() { printf '  %-34s %8s %12s\n' "$1" "$2" "$3"; }
row "" "burglar" "second way"

# SSH keys: ssh-keygen can print the public half of a key without a passphrase only if there is none
open=0; locked=0; unsure=0
for f in "$HOME"/.ssh/* "$HOME"/.ssh/*/*; do
  [ -f "$f" ] && /usr/bin/head -n 1 "$f" 2>/dev/null | /usr/bin/grep -q 'PRIVATE KEY-----' || continue
  if why=$(/usr/bin/ssh-keygen -y -P '' -f "$f" 2>&1 >/dev/null); then open=$((open + 1))
  elif [[ "$why" == *"incorrect passphrase"* ]]; then locked=$((locked + 1))
  else unsure=$((unsure + 1)); fi
done
row "SSH keys, open (ssh-keygen)" "$(get ssh-keys 1)" "$open"
row "SSH keys, locked (ssh-keygen)" "$(get ssh-keys 2)" "$locked"
[ "$unsure" = 0 ] || row "SSH keys ssh-keygen would not read" "" "$unsure"

lines() { { /usr/bin/grep -hE "$1" "${@:2}" 2>/dev/null || true; } | /usr/bin/wc -l | /usr/bin/tr -d ' '; }
row "npm tokens (grep)" "$(get npm 1)" "$(lines '_(authToken|auth|password)[[:space:]]*=' "$HOME/.npmrc")"
row "AWS keys (grep)" "$(get aws 1)" "$(lines '^[[:space:]]*aws_secret_access_key' "$HOME/.aws/credentials")"
row "Git passwords (grep)" "$(get git-credentials 1)" "$(lines '^https?://' "$HOME/.git-credentials" "$HOME/.config/git/credentials")"
row "GitHub CLI login (grep)" "$(get github-cli 1)" "$([ "$(lines 'oauth_token:' "$HOME/.config/gh/hosts.yml")" -gt 0 ] && echo 1 || echo 0)"

# .env files: a plain word search. It has no rule for examples, empty values or public keys, so it should find more
all=0; words=0; full=0
known='(sk_live_|sk-|gh[pousr]_|github_pat_|npm_|glpat-|xox[abp]-|hf_|AKIA|AIza)'
while IFS= read -r -d '' f; do
  all=$((all + 1))
  /usr/bin/grep -qiE '(SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)[A-Z0-9_]*[[:space:]]*=' "$f" 2>/dev/null && words=$((words + 1))
  /usr/bin/grep -viE '^[[:space:]]*(#|(export[[:space:]]+)?(NEXT_PUBLIC_|EXPO_PUBLIC_|VITE_|REACT_APP_|[A-Z0-9_]*(_UR[IL]|MAX_TOKENS)[[:space:]]*=))' "$f" 2>/dev/null |
    /usr/bin/grep -qiE "^[A-Z0-9_ ]*=[[:space:]]*[\"']?$known[^[:space:]]{16}|"'^[^=]*(SECRET|TOKEN|PASSWORD|PASSWD|API_?KEY|PRIVATE_?KEY|ACCESS_?KEY)[A-Z0-9_]*[[:space:]]*=[[:space:]]*["'\'']?[^[:space:]"'\'']{8}' && full=$((full + 1))
done < <(/usr/bin/find -x "$HOME" -maxdepth 7 \( -type d \( -path "$HOME/Library" -o -path "$HOME/Documents" -o -path "$HOME/Desktop" -o -path "$HOME/Downloads" \
    -o -path "$HOME/Pictures" -o -path "$HOME/Movies" -o -path "$HOME/Music" -o -path "$HOME/Public" -o -path "$HOME/Applications" \
    -o -name node_modules -o -name venv -o -name site-packages -o -name vendor -o -name Pods -o -name DerivedData -o -name __pycache__ -o -name '.?*' \) -prune \) \
    -o \( -name .env -o -name '.env.*' \) ! -name '*example*' ! -name '*sample*' ! -name '*template*' ! -name '*dist*' ! -name '*default*' \( -type f -o -type l \) -print0 2>/dev/null)
row ".env files, all (find)" "" "$all"
row ".env files, a secret word (grep)" "" "$words"
row ".env files, word or known key" "$(get env-files 1)" "$full"
echo
echo "  The last row may differ: burglar.py leaves out values that are placeholders, such as xxx or your-key."
