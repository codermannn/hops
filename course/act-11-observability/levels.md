# What you can see, and from where

Every tool in this course watches one place, and sees only what passes through that place. So the first question in any investigation isn't "which tool?" It's "at which level does the answer exist?" This page maps every observing tool the course uses to its level. It is for looking up, not for reading through.

### The levels, as one request passes through them

```
  a request, on behalf of someone        → who asked: XI 06c
     │
     ▼ the wire, encrypted or not        → tcpdump, tshark, key log: II 03, XI 06d
  node                                   → node shell, journalctl, kubectl top: V 08d, VI 02b, VII 10
   ├ interface, before the IP layer      → bpftool net, prog stats: XII 03
   ├ kernel: sockets, conntrack, NAT     → ss, conntrack, iptables counters: I 05, III 02b, IV 03
   ├ eBPF datapath (Cilium)              → cilium-dbg, Hubble flows: XII 04, 04b
   ├ kernel: what processes do           → Falco, bpftrace, bpftool: X 10, XII 01, 02
   └ Pod: its network namespace          → kubectl debug, nsenter: V 08b, IV 05b
      ├ mesh proxy: decrypts each call   → proxy counters, access log, XFCC: X 09b, XI 06e
      └ container: its cgroup            → cgroup files, cAdvisor: IV 01b, XI 03
         └ process: syscalls, files      → strace, lsof, /proc: I 01, I 03
            ├ its requests, from outside → Beyla: XII 05
            └ the app's own code         → logs, metrics, traces: XI 01–06b; uprobes: XII 02b

  beside all of it: the Kubernetes API   → get, events, audit log: V 01b, X 10
```

### Each level: the question, the tool, the blind spot

| Level | Question | Tool, and where it's taught | Blind spot |
|---|---|---|---|
| Process | which calls, which files? | `strace`, `lsof`, `/proc` ([I 01](../act-01-one-machine/01-the-fd-table.md), [I 03](../act-01-one-machine/03-minihttp-server.md)) | `strace` stops the program at every call, more than doubling a busy server's request time ([XII 01](../act-12-ebpf/01-watching-without-stopping.md)) |
| Interface | what is dropped before the kernel's IP layer? | `bpftool net show`, `bpftool prog show` with run statistics ([XII 03](../act-12-ebpf/03-before-iptables-sees-it.md)) | an XDP drop never reaches `tcpdump` or `iptables`; the drop count exists only if the program keeps one |
| Kernel network | which sockets, connections, NAT rules? | `ss` ([I 05](../act-01-one-machine/05-ports-and-proc-net-tcp.md)), `conntrack` ([III 02b](../act-03-the-internet/02b-conntrack.md)), `iptables` counters ([IV 03](../act-04-one-pretends-many/03-iptables-and-nat.md)) | which request; on a Cilium node all three are empty for Pod traffic ([XII 04b](../act-12-ebpf/04b-who-may-talk.md)) |
| eBPF datapath | where is this Service? who was refused, by name? | `cilium-dbg service list`, `bpf lb list` ([XII 04](../act-12-ebpf/04-ciliums-datapath-opened.md)); Hubble ([XII 04b](../act-12-ebpf/04b-who-may-talk.md)) | a capture shows backends, never Service addresses; flows are ports and flags, not HTTP; Hubble keeps 4,095 per node and costs each connection |
| Kernel events | did a process do something it shouldn't? which calls, how often? what is loaded? | Falco ([X 10](../act-10-cluster-security/10-seeing-it-happen.md)); `bpftrace` ([XII 01](../act-12-ebpf/01-watching-without-stopping.md)); `bpftool` ([XII 02](../act-12-ebpf/02-what-got-loaded.md)) | which Pod, when its lookup fails; probes need root or two capabilities ([XII 06](../act-12-ebpf/06-the-limits.md)) |
| The wire | who talked to whom, when, how much? | `tcpdump` ([II 03](../act-02-two-machines/03-icmp-and-udp.md)), `tshark` ([XI 06d](06d-what-the-wire-still-tells-you.md)) | inside TLS: only addresses, sizes, timing, host name, ALPN, and a TLS 1.2 certificate show |
| Encrypted calls | what was asked, and by whom? | key log ([XI 06d](06d-what-the-wire-still-tells-you.md)); the decrypting proxy ([XI 06e](06e-where-the-plain-text-lives.md)); a uprobe on the TLS library ([XII 02b](../act-12-ebpf/02b-reading-it-before-it-is-encrypted.md)) | nothing, but you need the keys or must be the end |
| Node | what is the machine doing? | `kubectl debug node/` ([V 08d](../act-05-kubernetes/08d-debug-node.md)), `journalctl` ([VI 02b](../act-06-control-plane/02b-what-starts-the-kubelet.md)), `kubectl top` ([VII 10](../act-07-workloads/10-choosing-the-number.md)) | the past; bursts shorter than a scrape |
| Pod | what does the app see? | `kubectl debug --target` ([V 08b](../act-05-kubernetes/08b-kubectl-debug.md)), `nsenter` ([IV 05b](../act-04-one-pretends-many/05b-entering-what-you-did-not-name.md)) | nothing it may enter; each look needs rights |
| Mesh proxy | every call between Pods: rate, errors, caller | proxy counters ([X 09b](../act-10-cluster-security/09b-a-proxy-beside-every-pod.md)), access log and XFCC ([XI 06e](06e-where-the-plain-text-lives.md)) | what the app did inside |
| Container | how much memory and CPU, against what limit? | cgroup files ([IV 01b](../act-04-one-pretends-many/01b-cgroups.md)), cAdvisor ([XI 03](03-a-number-a-process-keeps.md)) | which request used it; `free` shows the node |
| App logs | what did the program say? | `kubectl logs` ([XI 01](01-nothing-here-remembers.md)), Loki ([XI 02](02-copying-it-off-the-node.md)) | counts and rates; everything, once an unshipped Pod is gone |
| Requests, from outside the app | rate, errors, duration and edge-to-edge spans, with no code change | Beyla ([XII 05](../act-12-ebpf/05-watching-an-app-without-touching-it.md)) | who asked, which item, why a hop was slow; one trace across nodes only if it rewrites requests |
| App metrics | how much, how often, how slow? | Prometheus ([XI 04](04-the-loop-that-scrapes.md)), alerts ([XI 05](05-an-alert-is-a-loop.md)), Grafana ([XI 05b](05b-a-panel-is-a-query.md), [05c](05c-a-dashboard-for-3am.md)) | single requests; an unscraped target is silent |
| Traces | which hop was slow, for this request? | `traceparent` ([XI 06](06-which-request-was-slow.md)), Collector and Tempo ([XI 06b](06b-one-request-three-signals.md)) | hops that drop the header; sampled-away requests |
| Kubernetes API | what exists, and who changed it? | `kubectl get`, events ([V 01b](../act-05-kubernetes/01b-desired-state.md)), audit log ([X 10](../act-10-cluster-security/10-seeing-it-happen.md)) | anything not an API request; events last an hour |

### Four kinds of "who"

| Who | Proven by | Recorded in |
|---|---|---|
| The person | the token's `sub`, verified at the gateway | spans and logs, as a keyed pseudonym ([XI 06c](06c-whose-request-was-it.md)) |
| The program they came through | the token's `azp` | beside the person ([XI 06c](06c-whose-request-was-it.md)) |
| The calling workload | the mesh's mTLS certificate | the receiving proxy's log, and XFCC ([XI 06e](06e-where-the-plain-text-lives.md)) |
| The source IP | nothing: NAT rewrites it | not an identity ([IV 03d](../act-04-one-pretends-many/03d-when-nat-runs-out.md)) |

Lesson 06c's table has these same four rows. One more "who" sits outside requests: whoever changed the cluster, proven by the API server's authentication and recorded in the audit log ([X 10](../act-10-cluster-security/10-seeing-it-happen.md)).

### What only changing something can give you

Some answers don't exist until something writes them down. This is the list of what has to change, and who changes it.

| You want | What has to change | Where |
|---|---|---|
| one trace across services | every service forwards `traceparent` and sends its span | [XI 06](06-which-request-was-slow.md), [06b](06b-one-request-three-signals.md) |
| a log line you can find from a trace | the app writes `trace_id` into every line | [XI 06b](06b-one-request-three-signals.md) |
| a metric that points at a request | the app exposes exemplars in OpenMetrics; Prometheus runs with exemplar storage on | [XI 06b](06b-one-request-three-signals.md) |
| who asked | a gateway verifies the token and sets `baggage`; services copy it | [XI 06c](06c-whose-request-was-it.md) |
| which workload called | a mesh with strict mTLS | [X 09b](../act-10-cluster-security/09b-a-proxy-beside-every-pod.md), [XI 06e](06e-where-the-plain-text-lives.md) |
| logs that outlive the Pod | a shipper and a store | [XI 02](02-copying-it-off-the-node.md) |
| any usage numbers at all | metrics-server, installed | [VII 10](../act-07-workloads/10-choosing-the-number.md) |
| a record of API changes | an audit policy on the API server | [X 10](../act-10-cluster-security/10-seeing-it-happen.md) |
| inside TLS you don't terminate | the client's key log (test only), or a probe on the TLS library | [XI 06d](06d-what-the-wire-still-tells-you.md), [XII 02b](../act-12-ebpf/02b-reading-it-before-it-is-encrypted.md) |
| request rates for an app nobody instrumented | a mesh proxy, or eBPF auto-instrumentation on every node | [X 09b](../act-10-cluster-security/09b-a-proxy-beside-every-pod.md), [XII 05](../act-12-ebpf/05-watching-an-app-without-touching-it.md) |
| one trace across services nobody instrumented | Beyla's context propagation, which writes `traceparent` into their requests | [XII 05](../act-12-ebpf/05-watching-an-app-without-touching-it.md) |
| how many packets an XDP program dropped | the program counts them in a map: a change to the program | [XII 03](../act-12-ebpf/03-before-iptables-sees-it.md) |
| HTTP paths in Hubble's flows | an L7 policy, which sends the traffic through Cilium's proxy (not run here) | [XII 04b](../act-12-ebpf/04b-who-may-talk.md) |
| a night's history of flows | Hubble's exporter or metrics, into a store (not run here) | [XII 04b](../act-12-ebpf/04b-who-may-talk.md) |

Nothing on this page sees *inside* a process between a request arriving and the answer leaving, unless the process records it. That limit is architectural, not a missing tool ([XI 06](06-which-request-was-slow.md)).

### Named, but not run in this course

kube-state-metrics (the usual source of metrics about Kubernetes objects in a packaged Prometheus install), Jaeger (another trace store, in the same slot as Tempo), and Kiali (a mesh dashboard).

---

↑ **[Act XI overview](README.md)** · Prev: **[Breaking it on purpose](07-breaking-it-on-purpose.md)** · Next: **[Test yourself](test-yourself.md)** →
