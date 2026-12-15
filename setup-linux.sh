#!/usr/bin/env bash
# Run as your normal user on Ubuntu or Xubuntu; uses sudo where needed.
#
#   ./setup-linux.sh                     install prerequisites and run checks
#   ./setup-linux.sh --check             report missing prerequisites only
#   ./setup-linux.sh --lab-only          prepare Docker, kind and kubectl only
#   ./setup-linux.sh --check --lab-only  check lab prerequisites only
set -euo pipefail

check=0
lab_only=0
for arg in "$@"; do
  case "$arg" in
    --check) check=1 ;;
    --lab-only) lab_only=1 ;;
    *) echo 'usage: ./setup-linux.sh [--check] [--lab-only]' >&2; exit 2 ;;
  esac
done

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
missing=0
bad() { printf 'Missing: %s\n' "$*" >&2; missing=1; }
updated=0
apt_install() {
  if (( ! updated )); then sudo apt-get update; updated=1; fi
  sudo apt-get install -y "$@"
}
package_command() {
  command -v "$1" >/dev/null && return
  if (( check )); then bad "$1 ($2)"; else apt_install "$2"; fi
}
# The shared installer validates Ubuntu, architecture, normal-user access,
# and Docker readiness before the remaining setup can run.
lab_args=()
if (( check )); then lab_args+=(--check); fi
bash "$root/vm-setup/setup-lab.sh" "${lab_args[@]}"

if (( lab_only )); then
  echo 'Ready. Create or resume netlab using the Act V VM primer.'
  exit 0
fi

# Website tools, browser, lab images and course verification.
package_command git git
package_command python3 python3
if ! python3 -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null; then bad 'Python 3.11+ (use Ubuntu 24.04 or newer)'; fi
node_ok() {
  command -v npm >/dev/null && command -v node >/dev/null &&
    dpkg --compare-versions "$(node -p 'process.versions.node')" ge 22.23.4
}
if ! node_ok && (( ! check )); then
  package_command snap snapd
  if snap list node >/dev/null 2>&1; then
    sudo snap refresh node --classic --channel=24/stable
  else
    sudo snap install node --classic --channel=24/stable
  fi
  export PATH="/snap/bin:$PATH"
fi
if ! node_ok; then
  bad 'Node >= 22.23.4 and npm on PATH'
elif (( check )); then
  [[ -x "$root/site/node_modules/.bin/astro" ]] || bad 'site dependencies'
else
  (cd "$root/site" && npm ci --no-audit --no-fund && npm run sync && npm run check)
fi
if ! command -v chromium >/dev/null && ! command -v chromium-browser >/dev/null &&
   ! command -v google-chrome >/dev/null && ! command -v google-chrome-stable >/dev/null &&
   [[ ! -x ${PUPPETEER_EXECUTABLE_PATH:-} && ! -x ${CHROME_PATH:-} ]]; then
  if (( check )); then bad 'Chromium or Chrome'; else package_command snap snapd; sudo snap install chromium; fi
fi
if ! docker image inspect netlab >/dev/null 2>&1; then
  if (( check )); then bad 'netlab image'; else docker build -t netlab "$root/course/code"; fi
fi
if ! docker image inspect nicolaka/netshoot >/dev/null 2>&1; then
  if (( check )); then bad 'nicolaka/netshoot image'; else docker pull nicolaka/netshoot; fi
fi
if (( ! check )); then (cd "$root/tools" && python3 -m harness --strict); fi
if (( missing )); then exit 1; fi
echo 'Ready. Create or resume netlab using the Act V VM primer.'
