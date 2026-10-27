# lsof

Join a network connection back to the process and file descriptor that owns it.

**Mode:** read-only

## Reach for it when

- You know the port and need the process.
- A process holds a file or socket you cannot delete or unmount.

## Examples

```bash
lsof -i                       # every network connection with its owner
lsof -i :443                  # who holds this port
lsof -nP -i TCP -sTCP:LISTEN  # listeners only, no name lookups
lsof -p <pid>                 # one process's open files and sockets
```

## Flags that matter

| Flag | Means |
|---|---|
| `-i` | network files, optionally `-i :PORT` |
| `-n / -P` | no host / port name lookups (much faster) |
| `-p PID` | one process |
| `-sTCP:STATE` | filter by TCP state |

## Watch out

- Without `-n -P` it resolves every name and can take a long time.
- You only see other users' processes as root.
- `ss -p` answers the same question for sockets and is faster on a busy host.

## See also

[`ss`](ss.md)
