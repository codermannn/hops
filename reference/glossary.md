# Glossary

| Term | Means |
|---|---|
| **ARP** | Address Resolution Protocol: finds the MAC address for an IPv4 address on the local link. |
| **bridge** | A software switch that forwards frames between ports by learned MAC address. |
| **cgroup** | Kernel mechanism that limits and accounts for the resources of a group of processes. |
| **CIDR** | Notation for an address range, such as `10.0.0.0/24` (24 bits of network, 8 of host). |
| **ClusterIP** | A Service's virtual address. No interface holds it; rules rewrite packets sent to it. |
| **CNI** | Container Network Interface: the contract by which a runtime asks a plugin to wire a Pod's network. |
| **conntrack** | The kernel's table of tracked connections; the state behind NAT and stateful firewalls. |
| **CoreDNS** | The DNS server inside a Kubernetes cluster. |
| **DNAT / SNAT** | Rewriting the destination (before routing) or the source (after) address of a packet. |
| **EndpointSlice** | The list of Pod addresses behind a Service. kube-proxy reads it. |
| **ephemeral port** | The temporary source port a client gets for an outgoing connection. |
| **fd** | File descriptor: a process's handle on a file, socket or pipe. |
| **hairpin** | A packet that leaves a host and comes back to it through NAT, such as a Pod reaching itself through its own Service. |
| **Ingress / Gateway** | Kubernetes objects describing how HTTP traffic from outside reaches Services. |
| **iptables / nftables** | The Linux packet filter and NAT: the classic rule tool and its successor. |
| **kube-proxy** | Per-node component that programs Service rules (iptables, IPVS or nftables). |
| **MASQUERADE** | SNAT that uses the outgoing interface's current address. |
| **mTLS** | Mutual TLS: both sides present and verify certificates. |
| **MTU** | Maximum transmission unit: the largest packet an interface sends without fragmenting (1500 typical). |
| **namespace (network)** | An isolated copy of interfaces, routes and firewall rules. Each container usually has one. |
| **NAT** | Network address translation: rewriting addresses in packets in flight. |
| **NetworkPolicy** | Kubernetes object that restricts which Pods may talk to which. The CNI enforces it. |
| **NodePort** | A Service type that opens the same port on every node. |
| **overlay** | A virtual network carried inside another, such as VXLAN over UDP. |
| **pause container** | The tiny container that holds a Pod's namespaces open. |
| **Pod CIDR** | The address range a node assigns Pod IPs from. |
| **RST** | A TCP reset: the peer refusing or aborting a connection. |
| **SNI** | Server Name Indication: the hostname a TLS client announces so the server picks the right certificate. |
| **socket** | The kernel object behind a network connection; a file descriptor refers to it. |
| **TTL** | Time to live: hop limit on a packet, or cache lifetime of a DNS record. |
| **veth pair** | Two virtual interfaces joined like a cable; whatever enters one leaves the other. |
| **VLAN** | A tag that splits one physical link into separate layer-2 networks. |
| **VXLAN** | Tunnel that carries layer-2 frames inside UDP, used by overlay networks. |
| **WireGuard** | A small, fast VPN built into the Linux kernel. |
