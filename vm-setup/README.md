# How the lab setup works

Run `./setup-lab.sh` as your normal Ubuntu guest user. The portable lab bundle contains just this script and `kind-netlab.yaml`; it does not need the repository, Node, or course sources. Run `./setup-lab.sh --check` to inspect readiness without installing packages, changing groups, starting services, or pulling images. A missing requirement produces exit status 1; an unknown argument produces status 2.

## Step by step

1. **Parse options and locate files.** Bash enables `set -euo pipefail` so unexpected failures stop setup. The script finds its own directory, so the YAML is found even when invoked from another directory.
2. **Check the operating system and account.** It requires Ubuntu (including Xubuntu) and either amd64 or arm64. Run as the learner, without `sudo` in front of the script. Root execution is rejected because checking root's Docker access says nothing about the learner's access.
3. **Install basic packages.** Missing curl, certificate authorities and Docker are installed with Ubuntu's package manager. `apt-get update` runs only once when packages are needed. Individual system changes use `sudo`; normal checks run as you.
4. **Set Docker membership.** The script ensures the `docker` group exists and uses `usermod -aG docker` to append your account without removing existing groups. It distinguishes saved membership (`id -nG "$USER"`) from groups active in this shell (`id -nG`). A newly added membership or stale session makes the run report incomplete. Exit the guest, run `multipass shell hops-lab` on the laptop, and rerun setup. The script cannot change the groups of its parent login shell.
5. **Install verified clients.** The script checks kind against its pinned version and kubectl against its pinned minor release. Missing or incompatible clients are downloaded for the guest CPU into a temporary directory. SHA-256 verification must pass before installation to `/usr/local/bin`. The exit trap removes temporary downloads. An older binary earlier on PATH is reported.
6. **Check Docker's service and access.** Setup starts and enables the Docker system service if needed. `docker info` must succeed as the learner. A running service with inaccessible Docker is reported separately from a stopped service. After a fresh login, persistent access errors need inspection of the Docker context and socket permissions.
7. **Prepare the node image.** The image comes from the adjacent YAML. Setup compares the Docker server and cached image architecture with the guest and rejects conflicting `DOCKER_DEFAULT_PLATFORM` settings. It pulls the matching platform when needed. No cluster is created automatically.
8. **Report readiness.** Any missing requirement returns failure. On success the script prints the cluster creation command. Run that command from `vm-setup/`, then follow the primer's node and DNS readiness checks.

## Groups and privileges

| Permission | Why it is needed | How it is supplied |
|---|---|---|
| `docker` group inside the guest | Allows the learner, kind and Docker CLI to access the Docker daemon socket without sudo | Setup appends the learner to this group; a fresh login activates it |
| Existing sudo authorization inside the guest | Allows package installation, service startup, group changes and installation under `/usr/local/bin` | Provided by the Ubuntu guest account; setup does not grant administrative access |
| Ordinary user ownership of the home directory | Allows kind and kubectl to write and read `~/.kube/config` | Run cluster commands as the learner |

Docker membership grants root-equivalent control over the guest: the daemon can run privileged containers and mount host files. This is why the lab uses a disposable VM. Do not make the Docker socket world-writable to bypass membership checks.

No extra `root`, `adm`, `systemd-journal`, `netdev`, `kvm`, or `libvirt` group is required by these scripts. Networking experiments requiring elevated permissions use the lesson's explicit sudo or container commands. Multipass manages virtualization on the laptop separately; do not add guest users to host virtualization groups as a Docker fix. Existing groups are preserved.

Verify in a fresh guest shell:

```bash
id -nG
getent group docker
docker info
cd ~/vm-setup
./setup-lab.sh --check
```

`getent` shows saved membership; `id -nG` shows the active login groups. If sudo itself is denied, use the VM's provisioned administrator account to resolve access; setup cannot authorize itself.

## The repository's setup-linux.sh

The root `setup-linux.sh` parses `--check` and `--lab-only`, checks Ubuntu and architecture, and delegates lab preparation to this standalone script. A failed lab check stops full setup too, so resolve login or Docker errors and rerun.

With `--lab-only`, nothing else is required beyond the root script and `vm-setup/`. For the smallest transfer, copy only `vm-setup/` and invoke `setup-lab.sh` directly.

Without `--lab-only`, the root script also installs/checks Git and Python 3.11+, ensures Node and npm are available (using the Node snap when needed), installs and checks the site dependencies, ensures a browser is available, builds the `netlab` image from `course/code`, pulls `nicolaka/netshoot`, and runs the strict course harness under `tools/`. This requires the full checkout, including `site/` and `tools/`; copying only `course/code` is insufficient for full setup. Full `--check` inspects dependencies and images without installing them or running the build/harness.

If you only need the optional course image in the standalone guest, transfer `course/code` to `~/code` and run `docker build -t netlab ~/code`. This is separate from preparing kind.

The adjacent cluster YAML currently matches `course/act-05-kubernetes/kind-netlab.yaml`. Keep both copies identical when changing cluster versions or topology; the standalone copy must remain a regular file so the bundle works without the repository.

### Full setup sequence in detail

1. Parse `--lab-only` and `--check` in either order. Unknown options stop immediately with usage text.
2. Resolve the repository directory and validate Ubuntu and CPU architecture. Define package helpers that install only missing commands and refresh apt metadata at most once per script process.
3. Invoke `vm-setup/setup-lab.sh`, forwarding `--check` when requested. Bash's error handling stops the parent if the lab installer fails. This includes the expected first-run failure while new Docker membership awaits login.
4. Unless `--lab-only` was given, ensure Git and Python are present, then check Python is at least 3.11. Installing Python does not automatically upgrade an older Ubuntu release to a compatible Python.
5. Check both npm and Node, requiring Node >=22.23.4. If necessary, install snapd and install or refresh the classic Node snap on `24/stable`. Prepend `/snap/bin` for this process and recheck the actual executable on PATH. A later shell may need its own PATH correction if an older Node shadows the snap.
6. In normal mode, enter `site/`, run `npm ci --no-audit --no-fund`, regenerate course content with `npm run sync`, and run Astro's `npm run check`. In check mode, inspect the Astro executable under `site/node_modules` instead. This check does not replace a fresh type-check or production build.
7. Look for Chromium or Chrome on PATH, or an executable specified by `PUPPETEER_EXECUTABLE_PATH` or `CHROME_PATH`. Install the Chromium snap if none is found. These browser checks support the course's diagram tooling; setup does not render all diagrams.
8. Inspect the `netlab` and `nicolaka/netshoot` images. Build or pull missing images in normal mode; report them in check mode. An existing `netlab` image is reused, so source changes require an explicit rebuild.
9. In normal mode, run `python3 -m harness --strict` from `tools/`. A failed site command, image operation, or harness run stops setup with failure. Check mode skips these operations.
10. Exit 1 if a collected requirement is missing, otherwise print the readiness message. Neither script creates Kubernetes nodes, starts the development server, or removes existing lab data.

Setup leaves installed tools and cached images in place for the lessons. Its temporary download directory is removed automatically on exit, including checksum failures. To discard an entire disposable verification VM, delete only that named VM; avoid global Multipass purge commands that could erase unrelated deleted guests.

## Verification record — 27 November 2026

Verified on a fresh disposable Ubuntu 24.04 amd64 Multipass VM with 4 CPUs, 8 GiB RAM and a 35 GiB disk:

- Fresh `setup-linux.sh --lab-only --check` reported missing Docker, kind and kubectl and exited 1.
- First lab installation installed the tools, appended `ubuntu` to Docker membership while preserving its other groups, and exited 1 with the expected fresh-login instruction.
- A fresh login activated Docker access. Lab setup, its repeat invocation, root-script lab check and standalone check all passed.
- Invalid arguments exited 2; running the standalone installer as root exited 1; a conflicting arm64 platform setting on this amd64 VM was rejected.
- Full setup installed Node and Chromium, installed and synced site dependencies, passed Astro checks (50 files, zero errors/warnings), and built the course image. The first harness run found an omitted file in the verification archive and stale published word counts. After supplying the file and regenerating the counts, repeated full setup passed the strict harness with every invariant holding, followed by a successful full `--check`.
- Bash syntax and ShellCheck passed for both scripts. The installer's temporary download directory was absent after installation.

Cleanup: deleted and purged only `hops-setup-verify`, then removed the local verification archives and temporary logs. The existing `hops-lab` VM remained running and untouched.

Scope: this verifies the scripts' installation and check paths on amd64. It does not claim arm64 hardware execution, exhaustive failure-path coverage, or Kubernetes cluster creation, which is a separate primer step.
