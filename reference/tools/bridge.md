# bridge

Inspect a software bridge: learned MACs, port state and VLAN filtering.

**Mode:** changes state · live

## Reach for it when

- You need to know which port a MAC was learned on.
- Containers on one bridge cannot talk and you suspect L2 or VLAN filtering.

## Examples

```bash
bridge fdb show         # MAC to port: what the bridge has learned
bridge fdb show br br0  # one bridge only
bridge link show        # per-port state and which bridge each port belongs to
bridge vlan show        # the per-port VLAN table, which `ip` cannot show
bridge monitor          # stream fdb and port events
```

## Flags that matter

| Flag | Means |
|---|---|
| `fdb` | forwarding database |
| `link` | ports and their state |
| `vlan` | VLAN filtering table |

## Watch out

- `ip` creates and attaches bridges. `bridge` is for reading what they learned.
- Many Kubernetes CNIs do not use a bridge at all (they route per Pod). Empty output is normal there.

## See also

[`ip`](ip.md) · [Interfaces, addresses and routes cheat sheet](../cheatsheets/interfaces-and-routes.md)
