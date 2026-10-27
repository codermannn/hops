# Host, services and kernel settings

The machine under the network: services, logs, tunables and syscalls.

## Services

```bash
systemctl status <unit>     # state and recent logs
systemctl cat <unit>        # unit file and drop-ins
systemctl is-active <unit>  # one word; exit 3 = not running
systemctl daemon-reload     # re-read unit files
```

## Logs

```bash
journalctl -u kubelet -n 50 --no-pager            # last 50 lines
journalctl -u kubelet --since '-2min' --no-pager  # recent window
journalctl --disk-usage                           # how far back it can go
```

## Kernel settings

```bash
sysctl -a | grep <pattern>       # search tunables
sysctl net.ipv4.ip_forward       # read one
sysctl -w net.ipv4.ip_forward=1  # set until reboot
```

## What is a process doing

```bash
strace -f -p <pid>               # its system calls
strace -e trace=network <cmd>    # only network calls
strace -e trace=openat -f <cmd>  # which files it opens
strace -c <cmd>                  # a summary
lsof -p <pid>                    # its open files and sockets
```

## JSON in a shell

```bash
ip -j addr | jq '.[].addr_info[].local'                   # addresses as data
kubectl get pods -o json | jq -r '.items[].status.podIP'  # Pod IPs
```
