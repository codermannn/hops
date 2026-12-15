# On your Xubuntu laptop

Read the laptop's own network from an Xubuntu terminal. A terminal opened with `multipass shell hops-lab` shows the guest's network instead. Compare the default gateway in each shell to see the boundary.

| Question | Command | Where to look |
|---|---|---|
| Which interfaces have addresses? | `ip -br addr` | The active interface and its address |
| Which route will this packet take? | `ip route get 1.1.1.1` | Next hop after `via`, interface after `dev` |
| Who has answered on the local link? | `ip neigh` | Addresses, link-layer addresses and neighbour states |
| Which process owns a listening port? | `sudo ss -ltnp` | Local port and process name |
| Which DNS servers serve this link? | `resolvectl status` | Per-link DNS servers on a system using systemd-resolved |
| Where is the traffic? | `ip -s link` | Received and transmitted byte counters |
| Which rules exist in this namespace? | `sudo nft list ruleset` | Tables, chains and rules |
| Where is the Kubernetes cluster? | `kind get nodes --name netlab` in the guest | The two node containers in the guest engine |
