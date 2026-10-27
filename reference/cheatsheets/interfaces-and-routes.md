# Interfaces, addresses and routes

What the host looks like on the network, and how it decides where packets go.

## Interfaces and addresses

```bash
ip -br addr            # one line per interface
ip link show           # state, MTU and MAC
ip -d link show <dev>  # the link kind: veth, bridge, vxlan
ip -s link show <dev>  # counters
```

## Routes

```bash
ip route show            # the main routing table
ip route get 8.8.8.8     # what would be used for this destination
ip route show table all  # every table
ip rule show             # policy routing rules
```

## Neighbours

```bash
ip neigh show                # ARP/NDP cache
ip neigh del <ip> dev <dev>  # force a fresh ARP
```

## Bridges and the NIC

```bash
bridge fdb show   # MACs a bridge has learned
bridge link show  # bridge ports
ethtool <dev>     # link speed and duplex
ethtool -S <dev>  # hardware drop counters
```

## Change things (lost on reboot)

```bash
ip addr add 10.0.0.1/24 dev <dev>                # add an address
ip addr replace 10.0.0.1/24 dev <dev>            # set it, whether or not it exists
ip route add 10.2.0.0/24 via 10.0.0.2 dev <dev>  # a static route
ip link set <dev> up | mtu 1400 | master br0     # bring up, resize, enslave
```

## Watch for changes

```bash
ip monitor          # stream every change
ip -j -p link show  # JSON for scripts
```
