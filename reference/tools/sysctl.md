# sysctl

Read and set kernel tunables. Every key is a path under `/proc/sys`.

**Mode:** changes state

## Reach for it when

- Check a kernel networking setting (forwarding, conntrack limit, port range).
- Search for a tunable by name.

## Examples

```bash
sysctl -a | grep <pattern>             # search every tunable
sysctl net.ipv4.ip_forward             # read one
sysctl -w net.ipv4.ip_forward=1        # set it until reboot
sysctl net.netfilter.nf_conntrack_max  # the connection-tracking ceiling
cat /proc/sys/net/ipv4/ip_forward      # same value: dots are slashes
```

## Flags that matter

| Flag | Means |
|---|---|
| `-a` | all keys |
| `-w KEY=VALUE` | set |
| `--system` | reload /etc/sysctl.d and friends |

## Watch out

- `-w` is not persistent. Put the setting in `/etc/sysctl.d/*.conf` and run `sysctl --system`.
- Many `net.*` keys are per network namespace: a container can show different values from the host.
- `net.ipv4.ip_forward=1` is what lets a host route between interfaces. Kubernetes nodes need it.

## See also

[`conntrack`](conntrack.md) · [`ip`](ip.md)
