# journalctl

Read the systemd journal: the logs of services and the kernel.

**Mode:** read-only

## Reach for it when

- A unit failed and you need its logs.
- Reading what happened around a specific time.

## Examples

```bash
journalctl -u kubelet -n 50 --no-pager            # the last 50 lines for one unit
journalctl -u kubelet --since '-2min' --no-pager  # a bounded recent window
journalctl --disk-usage                           # how much the journal holds
journalctl --file <path>                          # read a journal file directly
```

## Flags that matter

| Flag | Means |
|---|---|
| `-u UNIT` | one unit |
| `-n N` | last N lines |
| `--since / --until` | time window |
| `-f` | follow |
| `-b` | this boot only |
| `-k` | kernel messages |

## Watch out

- `-- No entries --` may mean the window is empty, or that the journal is not persistent and the logs are gone.
- By default the journal can be kept in memory only. Check `/var/log/journal` exists if you need history across reboots.
- Add `--no-pager` in scripts.

## See also

[`systemctl`](systemctl.md)
