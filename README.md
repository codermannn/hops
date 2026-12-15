<p align="center"><img src="site/src/assets/hops-logo.svg" alt="hops" width="240"></p>

<p align="center">A self-paced, hands-on course.</p>

## Set up and run

Clone the repository once. If you already have a checkout, start in its root directory.

```bash
git clone git@github.com:codermannn/hops.git
cd hops
```

### Linux (Ubuntu or Xubuntu)

Run these commands as your regular user. The installer asks for `sudo` when needed.

```bash
./setup-linux.sh --check   # report missing requirements without installing anything
./setup-linux.sh           # install the lab tools and set up the course site
./setup-linux.sh --check   # verify the installation
```

The check exits with status 1 if anything is missing. It checks the lab first, so you may need to fix Docker access before it can check the site. If setup asks you to refresh Docker group membership, log out and back in, then rerun `./setup-linux.sh`.

For a VM that only needs Docker, kind and kubectl, use these commands instead.

```bash
./setup-linux.sh --lab-only --check
./setup-linux.sh --lab-only
./setup-linux.sh --lab-only --check
```

Follow the [kind walkthrough](course/act-05-kubernetes/kind-on-a-vm.md) to create the cluster. The [VM setup guide](vm-setup/README.md) covers installation and troubleshooting. See [Linux host commands](reference/linux-host.md) for network checks.

### macOS

Install [Homebrew](https://brew.sh/) first.

```bash
./setup.sh --check         # report missing requirements without installing anything
./setup.sh                 # install and verify dependencies
```

### Run the course site

After full setup on either platform, start the development server from the repository root.

```bash
cd site && npm run dev
```

Open [localhost:4321](http://localhost:4321) in your browser.

## Layout

| Path | What lives there |
|---|---|
| `course/` | The course source |
| `exam-prep/` | Companion study material |
| `reference/` | Reference pages and catalogues |
| `data/` | Data the tools read |
| `illustrations/` | Diagrams and their generator |
| `site/` | The static site |
| `tools/` | Generators and checks |
| `docs/` | Plans, notes and architecture |

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md).
