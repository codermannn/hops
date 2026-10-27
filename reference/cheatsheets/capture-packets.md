# Capture and read packets

Evidence of what actually crossed a link.

## Start a capture

```bash
tcpdump -i <dev> -nn          # one interface, no name resolution
tcpdump -i any -nn            # all interfaces
tcpdump -i <dev> -w cap.pcap  # save to a file
tcpdump -r cap.pcap -nn       # read it back
tcpdump -i <dev> -c 100 -s 0  # stop after 100 packets, full payload
```

## Filter (in the kernel)

```bash
tcpdump -nn 'tcp port 443'                    # by protocol and port
tcpdump -nn 'host 10.0.0.1 and not port 22'   # and / or / not
tcpdump -nn 'tcp[tcpflags] & tcp-syn != 0'    # SYN packets only
tcpdump -nn 'icmp[icmptype] == icmp-unreach'  # ICMP unreachable, including "fragmentation needed"
```

## Show more of each packet

```bash
tcpdump -nn -v  # TTL, id and flags
tcpdump -nn -X  # hex and ASCII payload
tcpdump -nn -e  # Ethernet headers: MACs and VLAN tags
```

## Captures look wrong?

```bash
ethtool -k <dev>                        # offloads: why packets look larger than the MTU
nsenter -t <pid> -n -- tcpdump -i eth0  # capture inside a container
```
