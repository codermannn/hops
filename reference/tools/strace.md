# strace

Trace the system calls a process makes.

**Mode:** live

## Reach for it when

- You need to know which files a program opens, or which network calls it makes.
- A process is slow or stuck and you want to see where it waits.

## Examples

```bash
strace -e trace=network <cmd>    # only the socket calls
strace -e trace=openat -f <cmd>  # which files it looks for, in order
strace -f -p <pid>               # attach to a running process and its children
strace -c <cmd>                  # summary counts per syscall
strace -T -tt <cmd>              # timestamps and time spent in each call
```

## Flags that matter

| Flag | Means |
|---|---|
| `-f` | follow forks |
| `-p PID` | attach |
| `-e trace=SET` | filter calls (network, file, openat…) |
| `-c` | summary only |
| `-T / -tt` | durations / timestamps |

## Watch out

- It slows the traced process a lot. Think twice before attaching to a busy production service.
- Attaching needs permission (`ptrace`): root, or a permissive `kernel.yama.ptrace_scope`.
- Use `-e trace=…` or the output is a firehose.

## See also

[`lsof`](lsof.md) · [Host, services and kernel settings cheat sheet](../cheatsheets/host-and-services.md)
