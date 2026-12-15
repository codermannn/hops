#!/usr/bin/env bash
# Set up Docker, kind and kubectl inside a Multipass Ubuntu guest.
# This script is self-contained: copy vm-setup/ into the guest and run it.
#
# Usage:
#   ./setup-lab.sh              # install everything and pull the node image
#   ./setup-lab.sh --check      # report-only: list what is missing, install nothing
set -euo pipefail

check=0
for arg in "$@"; do
  case "$arg" in
    --check) check=1 ;;
    *) echo 'usage: ./setup-lab.sh [--check]' >&2; exit 2 ;;
  esac
done

root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

kind_version=v0.32.0
kube_version=v1.36.1
missing=0
bad() { printf 'Missing: %s\n' "$*" >&2; missing=1; }

# ── Gate: Ubuntu / architecture ──────────────────────────────────────────────
if [[ $(uname -s) != Linux || ! -r /etc/os-release ]]; then
  echo 'Run setup in an Ubuntu guest.' >&2; exit 1
fi
# shellcheck source=/dev/null
. /etc/os-release
[[ $ID == ubuntu ]] || { echo "Expected Ubuntu, found $ID" >&2; exit 1; }
arch=$(dpkg --print-architecture)
case "$arch" in amd64|arm64) ;; *) echo "Unsupported architecture: $arch" >&2; exit 1 ;; esac

if (( EUID == 0 )); then
  echo 'Run this script as your normal guest user, without sudo; it uses sudo where needed.' >&2
  exit 1
fi

admin=(sudo)

# ── Package helpers ──────────────────────────────────────────────────────────
updated=0
apt_install() {
  if (( ! updated )); then "${admin[@]}" apt-get update; updated=1; fi
  "${admin[@]}" apt-get install -y "$@"
}
package_command() {
  command -v "$1" >/dev/null && return
  if (( check )); then bad "$1 ($2)"; else apt_install "$2"; fi
}

# ── Docker ───────────────────────────────────────────────────────────────────
package_command curl curl
if [[ ! -s /etc/ssl/certs/ca-certificates.crt ]]; then
  if (( check )); then bad 'ca-certificates'; else apt_install ca-certificates; fi
fi
package_command docker docker.io

# Run as the learner so Docker access and kubeconfig ownership are checked
# for the account that will actually run the lessons.
docker_user=$(id -un)
if command -v docker >/dev/null; then
  if ! getent group docker >/dev/null; then
    if (( check )); then bad 'docker group'; else "${admin[@]}" groupadd --system docker; fi
  fi
  if [[ " $(id -nG "$docker_user") " != *" docker "* ]]; then
    if (( check )); then
      bad "docker group membership for $docker_user; run setup without --check."
    else
      "${admin[@]}" usermod -aG docker "$docker_user"
      bad "Added $docker_user to docker (root-equivalent access). Exit, run multipass shell hops-lab on the laptop, then rerun setup."
    fi
  elif [[ " $(id -nG) " != *" docker "* ]]; then
    bad 'Docker membership is saved but this shell has old groups. Exit and log in again, then rerun setup.'
  fi
fi

# ── Download and verify binaries ─────────────────────────────────────────────
work=''
trap 'if [[ -n $work ]]; then rm -rf -- "$work"; fi' EXIT
install_client() {
  local name=$1 url=$2 sum_url=$3 digest
  if (( check )); then bad "$name ($4)"; return; fi
  if [[ -z $work ]]; then work=$(mktemp -d); fi
  curl -fLsS --retry 3 "$url" -o "$work/$name"
  curl -fLsS --retry 3 "$sum_url" -o "$work/checksum"
  digest=$(awk 'NR == 1 {print $1}' "$work/checksum")
  [[ $digest =~ ^[[:xdigit:]]{64}$ ]] || { echo "Invalid checksum for $name" >&2; exit 1; }
  printf '%s  %s\n' "$digest" "$work/$name" | sha256sum --check --status
  "${admin[@]}" install -m 0755 "$work/$name" "/usr/local/bin/$name"
  hash -r
}

kind_ok() { [[ $(kind version 2>/dev/null | awk '{print $2}') == "$kind_version" ]]; }
kubectl_ok() {
  kubectl version --client -o json 2>/dev/null | grep -Eq '"gitVersion"[[:space:]]*:[[:space:]]*"v1\.36\.[0-9]+"'
}

if ! kind_ok; then
  url="https://github.com/kubernetes-sigs/kind/releases/download/$kind_version/kind-linux-$arch"
  install_client kind "$url" "$url.sha256sum" "$kind_version"
fi
if ! kubectl_ok; then
  url="https://dl.k8s.io/release/$kube_version/bin/linux/$arch/kubectl"
  install_client kubectl "$url" "$url.sha256" 'v1.36.x'
fi
if (( ! check )); then
  kind_ok || bad "expected kind $kind_version first on PATH"
  kubectl_ok || bad 'expected kubectl v1.36.x first on PATH'
fi

# ── Docker daemon and service ────────────────────────────────────────────────
docker_ready=0
if command -v docker >/dev/null; then
  if ! docker info >/dev/null 2>&1 && (( ! check )) && ! systemctl is-active --quiet docker; then
    "${admin[@]}" systemctl enable --now docker
  fi
  if docker info >/dev/null 2>&1; then
    docker_ready=1
  elif systemctl is-active --quiet docker; then
    bad "Docker is running but your user cannot connect. Exit and re-enter the guest (group membership needs a fresh login)."
  else
    bad 'Docker daemon unavailable. Inspect systemctl status docker and docker context show.'
  fi
fi

# ── Pull the kind node image for the right platform ──────────────────────────
if (( docker_ready )); then
  platform="linux/$arch"
  engine_platform=$(docker version --format '{{.Server.Os}}/{{.Server.Arch}}')
  node_image=$(awk '$1 == "image:" {print $2; exit}' "$root/kind-netlab.yaml")
  if [[ $engine_platform != "$platform" ]]; then
    bad "Docker context points at $engine_platform. Select the local $platform engine."
  elif [[ -n ${DOCKER_DEFAULT_PLATFORM:-} && $DOCKER_DEFAULT_PLATFORM != "$platform" ]]; then
    bad "DOCKER_DEFAULT_PLATFORM=$DOCKER_DEFAULT_PLATFORM. Unset it for this $platform lab and rerun setup."
  else
    image_platform() { docker image inspect --format '{{.Os}}/{{.Architecture}}' "$node_image" 2>/dev/null; }
    if [[ $(image_platform) != "$platform" ]] && (( ! check )); then
      docker pull --platform "$platform" "$node_image"
    fi
    if [[ $(image_platform) == "$platform" ]]; then
      printf 'kind node image ready for %s\n' "$platform"
    else
      bad "matching kind node image ($platform). Run ./setup-lab.sh."
    fi
  fi
fi

if (( missing )); then exit 1; fi
echo 'Lab tools ready. Create the cluster with:'
echo '  kind create cluster --name netlab --config kind-netlab.yaml --wait 3m'
