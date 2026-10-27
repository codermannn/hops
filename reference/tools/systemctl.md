# systemctl

Inspect and control systemd services.

**Mode:** changes state

## Reach for it when

- A service will not start, or runs with a configuration you do not expect.

## Examples

```bash
systemctl status <unit>                               # state, main PID, cgroup and recent log lines
systemctl cat <unit>                                  # the unit file plus drop-ins, in merge order
systemctl show <unit> -p FragmentPath -p DropInPaths  # every file that defines it
systemctl is-active <unit>                            # one word; exit 3 means not running
systemctl daemon-reload                               # re-read unit files from disk
```

## Flags that matter

| Flag | Means |
|---|---|
| `status` | state and recent logs |
| `cat` | unit file and drop-ins |
| `show -p` | specific properties |
| `restart / reload` | act on a unit |

## Watch out

- After editing a unit file you must `daemon-reload`, or a `restart` runs the old definition.
- `systemctl cat` shows drop-ins that override the main file. The value you edited may not be the one in force.
- `status` shows only recent log lines; use `journalctl -u` for more.

## In containers and Kubernetes

On a kubeadm node the kubelet is a systemd unit: `systemctl status kubelet`, then `journalctl -u kubelet`.

## See also

[`journalctl`](journalctl.md) · [Host, services and kernel settings cheat sheet](../cheatsheets/host-and-services.md)
