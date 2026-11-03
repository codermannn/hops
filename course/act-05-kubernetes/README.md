# Act V — Many machines each pretend to be many

In 2015, Google published a paper with a deliberately boring title — *"Large-scale cluster management at Google with Borg"* — that quietly described how the company had, for the better part of a decade, run Search, Gmail, and YouTube. There was no per-application fleet of machines. There was one enormous shared pool of computers, and a piece of software called Borg that placed containers onto those machines the way an operating system places processes onto CPUs: you stated what you wanted to run and roughly how much it needed, and the scheduler found it a home, restarted it when it died, moved it when a machine failed, and crammed the leftovers into the gaps.

The insight was that a datacenter is just a very large computer, and a cluster manager is just its kernel. Kubernetes is the open-source reconstruction of that insight, started in 2014 by some of the same people, and it has eaten the industry.

**You don't need to have used Kubernetes before.** The lessons come in five groups, called Parts, listed [below](#the-lessons--read-in-this-order). Part 1 (lessons 00 to 01b) starts from first principles: the jobs you did by hand in Act IV, why one person can't keep doing them across many machines, and the one program Kubernetes runs for each job. It teaches you just enough `kubectl` to follow the rest. From Part 2 on (lesson 02 onwards), every lesson does a Kubernetes job **by hand first**, inside a real node, and then watches Kubernetes do the same thing.

Throughout, we keep asking the one question from the orientation: *what is the file here, who reads it, who writes it?* — and the central question stays the same as it has been since page one: **how do we make `write()` on one machine become `read()` on another?**

After this act you will be able to look at any Kubernetes networking object and name the Act I–IV primitive underneath it; trace a packet from a Pod's `write()` to a Service address, through the iptables chains, to a destination Pod's `read()`, naming every rule it hits; and debug a broken cluster network call with a five-question method where the answer to every question is in a file.

## The map

Each lesson starts with the slice of this map it is about. [Lesson 00](00-why-kubernetes.md) builds the whole map from the jobs you list yourself.

```mermaid
flowchart TB
  YOU["you: kubectl"]
  subgraph CP["control plane: once for the cluster"]
    API["API server<br/>what you asked for"]
    SCH["scheduler<br/>which node"]
    CTL["controllers<br/>keep N copies"]
  end
  subgraph N1["node: every machine"]
    KL["kubelet<br/>start, watch, restart"]
    RT["container runtime<br/>start programs"]
    CNI["CNI plugin<br/>namespace, cable, address"]
    KP["kube-proxy<br/>Service NAT rules"]
    POD["Pods the scheduler<br/>placed on this node"]
  end
  DNS["CoreDNS<br/>names for Services<br/>just an app: a few Pods,<br/>on whichever nodes they land"]
  YOU -->|HTTPS| API
  SCH --- API
  CTL --- API
  API -->|"watched by"| KL
  API -->|"watched by"| KP
  KL --> RT
  RT --> CNI
  RT --> POD
  DNS -.->|"runs as"| POD
```

CoreDNS sits outside the node box because it isn't on every machine: it's a couple of ordinary Pods, placed like your apps.

## The lab for this act

Act V runs on **kind** (Kubernetes IN Docker): a real two-node cluster on your laptop, where each node is a Docker container you can open a shell in. [Lesson 01](01-lab-with-kind.md) builds it in about a minute. Acts VI to XI use the same cluster.

Every command block says where it runs: `# [mac]` (your terminal), `# [node]` (inside a node, via `docker exec`) or `# [pod]` (inside a Pod). Lesson 00 also uses `# [lab]`, its netshoot container. [Lesson 01a](01a-talking-to-the-cluster.md) shows you all three of the others.

## The lessons — read in this order

Each lesson does one thing and ends with a link to the next. Lessons marked **Go deeper** are optional: skip them on a first pass, and come back when you want more.

**Part 1 · Meet the cluster**

- **00 · [Why Kubernetes exists](00-why-kubernetes.md)** — run one app by hand, break it twice, and list the jobs. Kubernetes is one program per job.
- **01 · [A cluster on your laptop](01-lab-with-kind.md)** — build the kind cluster, find the parts inside a node, and see where its first eleven Pods came from.
- **01a · [Talking to the cluster](01a-talking-to-the-cluster.md)** — `kubectl` is HTTPS to one API server. Kubeconfig, contexts, Kubernetes namespaces, and the three places to type.
- **01b · [You ask, the cluster does](01b-desired-state.md)** — delete a Pod and a new one appears. Crash a program and it restarts. Who does which, and who picks the node.
- **01c · [What's in the cluster](01c-whats-in-the-cluster.md)** — objects as filled-in forms in a filing cabinet: the kinds, one form's four parts, and the clerk that checks each form against its kind's schema.
- **01d · [Who made it?](01d-who-made-it.md)** — a deleted Pod keeps coming back. Follow each form's owner up the chain, see why the fix goes at the top, and meet the garbage collector.

**Part 2 · One Pod, wired**

- **02 · [The Pod — one network namespace, shared](02-pod-networking.md)** — what holds a Pod's IP while its program is down?
- **03 · [CNI — the veth-pair installer](03-cni.md)** — run the plugin by hand and watch it build a Pod's cable, address and routes.
- **03a · [The node's end of the cable](03a-the-nodes-end-of-the-cable.md)** — why every cable has the same address, why there's no bridge, and which Pods skip the wiring.
- **03b · [Pod to Pod, across nodes](03b-pod-to-pod.md)** — is there a tunnel between the nodes? Capture the wire, find the one route, delete it, and watch it come back.

**Part 3 · Finding Pods**

- **04 · [Services and kube-proxy](04-services.md)** — write a two-Pod front door by hand with `DNAT`, then read the rules kube-proxy writes for a Service.
- **Go deeper:** 04b · [Where kube-proxy runs out of road](04b-kube-proxy-limits.md) — rules per Service, coin flips, and what nftables, IPVS and eBPF change.
- **05 · [CoreDNS](05-coredns.md)** — the DNS server is a Service too. The search list, and why `ndots:5` costs queries.
- **Go deeper:** 05b · [Service shapes](05b-service-shapes.md) — headless Services, SRV, affinity, NodePort and ExternalName.

**Part 4 · The edges**

- **06 · [Ingress — the front door](06-ingress.md)** — NAT rules can't tell two websites on one address apart. A proxy that reads the name can.
- **Go deeper:** 06b · [Gateway API](06b-gateway-api.md) — Ingress's successor: three objects, each pointing at the one above, and a route that needs both sides to agree.
- **Go deeper:** 06c · [Splitting traffic by weight](06c-traffic-split.md) — a canary Ingress can't express without an annotation, written as a real field.
- **07 · [Network Policy](07-network-policy.md)** — a firewall rule by label, and the program on the node that must enforce it.
- **Go deeper:** 07b · [The four shapes of a NetworkPolicy](07b-policy-shapes.md) — AND vs OR, and the egress rule that breaks DNS.

**Part 5 · When it breaks**

- **08 · [The debugging method](08-debugging.md)** — five questions, in order, each run on a real Pod.
- **08b · [A shell beside the app](08b-kubectl-debug.md)** — look inside a bare Pod by hand from the node, then with `kubectl debug`: what an ephemeral container shares, and why it can't be removed.
- **08c · [A copy of the Pod](08c-debug-copy.md)** — debug a crash-looping Pod through a changed copy, and the two traps of keeping its labels.
- **08d · [A shell on the node](08d-debug-node.md)** — what `kubectl debug node/…` can see under each profile, and which of the three tools to use when.
- **09 · [The method in action](09-debugging-walkthrough.md)** — break an app, read the ticket, and find the fault.

To place any kind of object you meet, all 67 are on one page: **[Every built-in kind →](kinds.md)**. When you've finished them all, do the recall exercise from memory (answers hidden): **[Test yourself →](test-yourself.md)**. Then prove you can *use* it with the symptom-first **[Diagnose it →](diagnose.md)** drills, which break a real cluster four ways and tell you nothing but the symptom. To look something up rather than learn it, use [the instrument panel](../../reference/index.md).

## Words, to look up

New words arrive a few at a time, each explained where it's first needed. This table collects them for when one stops you.

| Word | Plain meaning | Met in |
|---|---|---|
| **cluster** | A group of machines run as one | 00 |
| **node** | One machine in the cluster. Runs the kubelet, a container runtime, a CNI plugin and kube-proxy | 00 |
| **control plane** | The programs that decide for the whole cluster: API server, etcd, scheduler, controllers | 00 |
| **Pod** | One app's network namespace, with its cable and address, and the program(s) inside | 00, 02 |
| **kubectl** | The command-line tool. Every command is an HTTPS request to the API server | 00, 01a |
| **kind** | A tool that builds a cluster whose nodes are Docker containers | 01 |
| **static Pod** | A Pod the kubelet runs from a file on its node. The control plane runs this way | 01 |
| **DaemonSet** | "One copy of this Pod on every node" | 01 |
| **Deployment** | "Keep N copies of this Pod running somewhere" | 01, 01b |
| **`crictl`** | containerd's own listing tool, the `docker ps` of a node | 01 |
| **kubeconfig** · **context** | The file telling `kubectl` where the cluster is · one named "this cluster, as this user" | 01a |
| **Kubernetes namespace** | A folder for objects (`-n kube-system`). **Not** a network namespace | 01a |
| **desired state** | You write what you want (`spec`). The cluster keeps making it true (`status`) | 01b |
| **label** | A `key=value` tag on any object, used to select it (`app=web`) | 01b |
| **scheduler** · **taint** · **toleration** · **nodeSelector** | Picks a node · pushes Pods away from a node · a Pod's "I accept this taint" · "only nodes with this label" | 01b, 06 |
| **pause** · **sidecar** | The do-nothing process every Pod starts first; the others join its namespaces · a helper program in the same Pod | 02 |
| **CNI** · **CNI plugin** | The standard for asking a program to build a Pod's network · a program that follows it (`ptp`, `host-local`). kind's set is kindnet | 03 |
| **IPAM** | Handing out Pod addresses and remembering which are taken (`/run/cni-ipam-state/`) | 03 |
| **CRI** | The language the kubelet speaks to containerd. `crictl` speaks it too | 03 |
| **hostNetwork** | A Pod that uses the node's own network namespace and address, with no veth (kube-proxy, kindnet) | 03 |
| **flat network** | Every Pod reaches every Pod at its own address, with no NAT in between | 03b |
| **podCIDR** | A node's slice of Pod addresses, like `10.244.1.0/24`, recorded on the Node object | 03b |
| **overlay** · **BGP** | Wrapping Pod packets in node-to-node ones (VXLAN, IP-in-IP) · teaching routers where each slice lives | 03b |
| **Service** · **ClusterIP** | A stable address in front of changing Pods, made of NAT rules. The address is on no interface | 04 |
| **kube-proxy** | Writes those NAT rules on every node, from the EndpointSlices | 04 |
| **selector** · **EndpointSlice** | The labels a Service's Pods must carry · the list of ready Pod addresses that match | 04 |
| **CoreDNS** · **search list** · **`ndots`** | The cluster's DNS server, itself behind a Service at `10.96.0.10` · the suffixes tried on a short name · when they're tried | 05 |
| **Corefile** · **ConfigMap** | CoreDNS's config file · the object it's kept in | 05 |
| **headless Service** · **NodePort** | No ClusterIP; DNS returns every Pod's address · a port on every node for outside traffic | 05b |
| **reverse proxy** | A server that accepts a request and makes a new one to the right backend | 06 |
| **Ingress** · **Ingress controller** | A routing table: this host to that Service · the proxy Pod that reads the name (SNI, `Host:`) and forwards. NAT rules can't read names | 06 |
| **Secret** · **admission webhook** | An object holding small sensitive files, base64 only · a check the API server asks before storing an object | 06 |
| **Gateway API** · **CRD** · **reconciliation** | Ingress's successor, split into GatewayClass, Gateway and HTTPRoute · a kind of object added to the API server at runtime · watch an object, make the world match it | 06b |
| **annotation** · **weight** | A free-text note on an object that Kubernetes stores and never reads · a route field that sends each backend its share of requests | 06c |
| **NetworkPolicy** · **default-deny** | Which Pods may talk to which, by label. Only works if the CNI plugin enforces it · once a policy selects a Pod, only what's allowed gets in | 07 |
| **netfilter queue** | A rule that hands a packet to a userspace program and waits for its verdict (kindnet's queue 101) | 07 |
| **ephemeral container** | A temporary extra container that `kubectl debug` adds to a running Pod. It can be added, never removed | 02, 08b |
| **PID namespace** · **capability** · **subresource** | A private numbering of processes · one named piece of root's powers (`NET_ADMIN`, `SYS_PTRACE`) · a sub-path of an object with its own rules (`pods/ephemeralcontainers`) | 08b |
| **profile** | A preset of permissions `kubectl debug` gives its container: `general`, `baseline`, `restricted`, `netadmin`, `sysadmin` | 08b, 08d |
| **`--copy-to`** · **`--keep-labels`** | Debug a changed copy of a Pod · keep its labels, so policies and Services treat it as the original | 08c |
| **`/host`** · **privileged** | Where a node debug Pod sees the node's files · every capability and device | 08d |

## What breaks here

Kubernetes assembles all of Act IV automatically, thousands of times a second, across hundreds of machines. That automation is wonderful right up until something doesn't connect — and then you are standing in front of a Pod that "can't reach the database," with a dozen layers of namespace, veth, routes, NAT, DNS and TLS between the two, every one of which Kubernetes built for you and any one of which could be the culprit.

The cure is not more magic. The cure is to remember that every layer is still a file, and to read the files in order. First see the whole machine working in [the whole stack](../the-whole-stack.md) — one packet from `write()` to `read()` across all five layers. Then learn the diagnostic walk for when it breaks: [the five-question method](08-debugging.md) and its [worked example](09-debugging-walkthrough.md), and then go break a cluster on purpose in [Diagnose it](diagnose.md).

> **The question to carry forward:** when the abstraction breaks, which file do you read first, and which do you read next?

## Then keep going

This act teaches the network, and shows the control plane only from the outside. kube-proxy "watches the API server"; the kubelet "writes `/etc/resolv.conf`"; a controller "notices" a missing Pod. Watched how, from where? **[Act VI opens the control plane](../act-06-control-plane/README.md)**, and the surprise is how little is inside: one document store, and a set of processes that each watch it for one specific discrepancy.
