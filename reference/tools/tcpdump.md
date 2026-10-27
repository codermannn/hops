# tcpdump

Capture packets on an interface and print or save them.

**Mode:** live

## Reach for it when

- You need to see exactly what crossed a link.
- A handshake, retransmission, MTU or DNS problem needs evidence.

## Examples

```bash
tcpdump -i <dev> -nn                         # no name or port resolution: always start here
tcpdump -i any -nn                           # every interface at once
tcpdump -nn 'tcp port 443'                   # filter by protocol and port
tcpdump -nn 'host 10.0.0.1 and not port 22'  # combine with and / or / not
tcpdump -nn 'tcp[tcpflags] & tcp-syn != 0'   # SYN packets only
tcpdump -i <dev> -w cap.pcap                 # save for Wireshark
tcpdump -r cap.pcap -nn                      # read a saved capture
tcpdump -nn -e                               # include Ethernet headers: MACs and VLAN tags
```

## Flags that matter

| Flag | Means |
|---|---|
| `-nn` | no DNS or port-name lookups |
| `-i DEV` | interface (`any` for all) |
| `-w / -r` | write / read a file |
| `-c N` | stop after N packets |
| `-s 0` | capture whole packets |
| `-X` | hex and ASCII payload |

## Watch out

- Needs root (or `CAP_NET_RAW`).
- The filter is applied in the kernel *before* capture. Write it, do not pipe to `grep` on a busy link.
- `-i any` records with a different link header and hides MACs. Capture on a specific device when you need them.
- NIC offloads can make packets look larger than the MTU. See `ethtool -k`.

## In containers and Kubernetes

To capture inside a Pod, enter its namespace: `nsenter -t <pid> -n -- tcpdump -i eth0 -nn`.

## See also

[`ethtool`](ethtool.md) · [`nsenter`](nsenter.md) · [Capture and read packets cheat sheet](../cheatsheets/capture-packets.md)
