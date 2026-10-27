#!/usr/bin/env bash
# setup.sh — everything this repository needs, on a Mac. Safe to run again.
#
#   ./setup.sh            install what is missing, then verify
#   ./setup.sh --check    only report what is missing; install nothing
#
# Needs: macOS and Homebrew (https://brew.sh). It never uses sudo and never edits your shell config.

set -euo pipefail

CHECK_ONLY=0
case "${1:-}" in
  "") ;;
  --check) CHECK_ONLY=1 ;;
  *) echo "usage: ./setup.sh [--check]" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NODE_MIN="22.23.4"      # keep in step with "engines" in site/package.json (CI uses site/.nvmrc)
PYTHON_MIN="3.11"       # CI runs 3.13; the tools use only the standard library
MISSING=0

say()  { printf '\n\033[1m%s\033[0m\n' "$*"; }
ok()   { printf '  \033[32m✓\033[0m %s\n' "$*"; }
bad()  { printf '  \033[31m✗\033[0m %s\n' "$*"; MISSING=$((MISSING + 1)); }
note() { printf '    %s\n' "$*"; }

# version_ge A B — true when dotted version A >= B.
version_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -t. -k1,1n -k2,2n -k3,3n | head -n1)" = "$2" ]; }

# need LABEL TEST-COMMAND INSTALL-COMMAND — report, and install unless --check.
need() {
  local label="$1" test_cmd="$2" install_cmd="$3"
  if eval "$test_cmd" >/dev/null 2>&1; then ok "$label"; return; fi
  if [ "$CHECK_ONLY" = 1 ]; then bad "$label — missing (run ./setup.sh)"; return; fi
  echo "  … installing $label"
  if eval "$install_cmd" && eval "$test_cmd" >/dev/null 2>&1; then ok "$label"; else bad "$label — install failed"; fi
}

node_ok()   { command -v node >/dev/null && version_ge "$(node -p 'process.versions.node')" "$NODE_MIN"; }
python_ok() { command -v python3 >/dev/null && version_ge "$(python3 -c 'import platform; print(platform.python_version())')" "$PYTHON_MIN"; }
chrome_ok() { [ -d "/Applications/Google Chrome.app" ] || [ -d "/Applications/Chromium.app" ]; }

say "Platform"
if [ "$(uname -s)" != "Darwin" ]; then bad "this script is for macOS (found $(uname -s))"; exit 1; fi
ok "macOS $(sw_vers -productVersion)"
if ! command -v brew >/dev/null; then
  bad "Homebrew is missing — install it from https://brew.sh, then run ./setup.sh again"
  exit 1
fi
ok "Homebrew"
command -v git >/dev/null && ok "git" || bad "git — run: xcode-select --install"

say "Site and checks (Node, Python)"
need "Node >= $NODE_MIN" node_ok "brew install node@24 && brew link --overwrite --force node@24"
need "Python >= $PYTHON_MIN" python_ok "brew install python"

say "Lab (Docker, kind, kubectl)"
need "Docker Desktop" "command -v docker" "brew install --cask docker"
need "kind" "command -v kind" "brew install kind"
need "kubectl" "command -v kubectl" "brew install kubernetes-cli"

say "Diagram check (a browser for mermaid-cli)"
need "Google Chrome" chrome_ok "brew install --cask google-chrome"

if ! node_ok || ! python_ok; then
  note "Node or Python is still too old on your PATH. If Homebrew installed it, open a new terminal"
  note "or add its bin directory to PATH (brew prints the line), then run ./setup.sh again."
fi

say "Site dependencies"
if node_ok && [ -f "$ROOT/site/package-lock.json" ]; then
  if [ "$CHECK_ONLY" = 1 ]; then
    [ -d "$ROOT/site/node_modules" ] && ok "site/node_modules present" || bad "site/node_modules — run ./setup.sh"
  else
    (cd "$ROOT/site" && npm ci --no-audit --no-fund) && ok "npm ci" || bad "npm ci failed"
  fi
else
  bad "site dependencies skipped (Node not ready)"
fi

say "Lab image"
if command -v docker >/dev/null && docker info >/dev/null 2>&1; then
  if docker image inspect netlab >/dev/null 2>&1; then
    ok "image netlab"
  elif [ "$CHECK_ONLY" = 1 ]; then
    bad "image netlab — run ./setup.sh"
  else
    docker build -q -t netlab "$ROOT/course/code" >/dev/null && ok "built image netlab" || bad "docker build failed"
  fi
  docker image inspect nicolaka/netshoot >/dev/null 2>&1 && ok "image nicolaka/netshoot" \
    || { [ "$CHECK_ONLY" = 1 ] && bad "image nicolaka/netshoot — run ./setup.sh" \
         || { docker pull -q nicolaka/netshoot >/dev/null && ok "pulled nicolaka/netshoot" || bad "docker pull failed"; }; }
else
  bad "Docker is not running — open Docker Desktop, wait for the whale icon to settle, then run ./setup.sh again"
fi

say "Verification"
if python_ok; then
  (cd "$ROOT/tools" && python3 -m harness --strict >/dev/null 2>&1) && ok "course checks (harness) pass" || bad "course checks fail — run: cd tools && python3 -m harness --strict"
fi
if node_ok && [ -d "$ROOT/site/node_modules" ]; then
  (cd "$ROOT/site" && npm run --silent check >/dev/null 2>&1) && ok "site type-check passes" || bad "site type-check fails — run: cd site && npm run check"
fi

echo
if [ "$MISSING" -eq 0 ]; then
  say "Ready."
  note "Read the course:   cd site && npm run dev      (http://localhost:4321)"
  note "Check your edits:  see CONTRIBUTING.md"
  note "The kind cluster is created by the lesson that needs it (Act V, lesson 01)."
else
  say "$MISSING item(s) need attention — see the ✗ lines above."
  exit 1
fi
