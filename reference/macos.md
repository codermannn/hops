# On a Mac

macOS has no `/proc` and no `ip`. The Linux tools in this reference run inside a Linux machine: a container, or the VM Docker Desktop runs. The native equivalents:

| You want | Linux | macOS |
|---|---|---|
| Interfaces and addresses | `ip -br addr` | `ifconfig` |
| Routing table | `ip route` | `netstat -rn` |
| Route for one destination | `ip route get <ip>` | `route -n get <ip>` |
| ARP cache | `ip neigh` | `arp -a` |
| Listening sockets | `ss -tuln` | `lsof -nP -iTCP -sTCP:LISTEN` |
| Who owns a port | `ss -tanp` | `lsof -i :<port>` |
| DNS configuration | `cat /etc/resolv.conf` | `scutil --dns` |
| Flush the DNS cache | not needed (no system cache by default) | `sudo dscacheutil -flushcache; sudo killall -HUP mDNSResponder` |
| Packet capture | `tcpdump -i <dev> -nn` | `sudo tcpdump -i en0 -nn` |
| Firewall rules | `iptables`, `nft` | `pfctl -sr` |
| Live traffic per process | `ss -tp` | `nettop` |
| Throughput to the internet | `iperf3` | `networkQuality` |

`ping`, `traceroute`, `dig`, `curl`, `nc` and `nmap` work the same, with small flag differences (for example the don't-fragment flag is `-D` on macOS and `-M do` on Linux).

## Getting a Linux shell

```bash
docker run --rm -it --privileged --pid=host --network host alpine sh
```

On Docker Desktop this puts you in the Linux VM, not on your Mac. `nsenter -t 1 -a sh` from there reaches the VM's own namespaces. With `kind`, each Kubernetes node is a container: `docker exec -it <node> bash`.
