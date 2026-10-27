# Reachability, path and speed

Can I reach it, where does it break, and how fast is it?

## Is it up

```bash
ping -c 4 <host>                                            # four probes
nc -z -v -w 2 <host> 443                                    # is the TCP port open
curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' <url>  # does HTTP answer
```

## Where does it break

```bash
traceroute -n <host>         # the hops
traceroute -T -p 443 <host>  # TCP probes through a firewall
mtr -n -r -c 100 <host>      # per-hop loss over 100 cycles
```

## MTU

```bash
ping -M do -s 1472 <host>  # 1500-byte, do-not-fragment probe
ip -d link show <dev>      # the interface's MTU
```

## How fast

```bash
iperf3 -s                    # server (on the far end)
iperf3 -c <host>             # TCP throughput, one stream
iperf3 -c <host> -P 8        # eight parallel streams
iperf3 -c <host> -u -b 100M  # UDP loss and jitter at 100 Mbit/s
```
