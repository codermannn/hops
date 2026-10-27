# ethtool

Read and set what the NIC itself reports: link speed, offloads, rings and hardware counters.

**Mode:** changes state

## Reach for it when

- `tcpdump` shows packets larger than the MTU.
- You suspect a duplex, speed or ring-buffer problem, or drops the kernel counters do not show.

## Examples

```bash
ethtool <dev>                     # negotiated speed, duplex, link detected
ethtool -i <dev>                  # driver and firmware version
ethtool -k <dev>                  # every offload feature and whether it is on
ethtool -K <dev> tso off gro off  # turn offloads off so captures show real frames
ethtool -S <dev>                  # per-queue hardware counters, including drops
ethtool -g <dev>                  # ring buffer sizes
```

## Flags that matter

| Flag | Means |
|---|---|
| `-k / -K` | show / set offloads |
| `-S` | hardware statistics |
| `-g` | ring sizes |
| `-i` | driver info |

## Watch out

- Offloads (TSO, GRO) make `tcpdump` show 64 KB "packets" on a 1500-byte link. The wire is fine; the capture point is above the segmentation.
- `-K` and similar changes are not persistent.
- Virtual NICs (veth, bridge) report little. Run it against the physical or virtio device.

## See also

[`tcpdump`](tcpdump.md) · [`ip`](ip.md)
