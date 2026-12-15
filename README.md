<p align="center"><img src="site/src/assets/hops-logo.svg" alt="hops" width="240"></p>

<p align="center">A self-paced, hands-on course.</p>

## Set up and run

On a Mac with [Homebrew](https://brew.sh):

```bash
git clone git@github.com:lohiarahul/hops.git
cd hops
./setup.sh                  # installs and verifies everything; safe to run again
cd site && npm run dev      # http://localhost:4321
```

`./setup.sh --check` reports what is missing without installing anything.

On Ubuntu or Xubuntu, run `./setup-linux.sh` from the repository root. Use `./setup-linux.sh --lab-only` for Docker, kind and kubectl. See the [VM setup guide](vm-setup/README.md), [kind walkthrough](course/act-05-kubernetes/kind-on-a-vm.md) and [Linux host commands](reference/linux-host.md).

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
