# Plan: nft, until it is second nature

*A plan, not a pass plan. No lesson is written until the reader approves this plan and the open decisions at the
end are settled. Nothing is committed. Requested by the reader on 3 Nov 2026. It goes ahead of the "after the
capstone" order in `docs/tool-curriculum-plan.md` because they asked for it directly.*

## The goal, in the reader's words

A dedicated nftables course that starts from basics, builds a firewall, NAT, a proxy and a reverse proxy, and
then shows how to read a Kubernetes node's rules well enough to master debugging. Using `nft` should feel like
`ls`: you remember where to look without thinking about it. `grep` is taught alongside it. The reader will never
write iptables. The existing acts stay unchanged.

## What the lab already gives us (checked on netlab, 3 Nov 2026)

| Fact | Evidence |
|---|---|
| Nodes run nft 1.1.3 and iptables 1.8.11 with the nf_tables backend, on kernel 7.0.12 | `nft --version`, `iptables --version`, `uname -r` on both nodes |
| The netshoot image has nft 1.1.6, python3, ping, socat, conntrack, tcpdump, curl and jq | `command -v` inside `nicolaka/netshoot` |
| The worker has 7 tables. 6 come from iptables-nft (kube-proxy, kind-masq-agent) and 1 is native: `inet kindnet-network-policies` | `nft list tables` |
| kindnet's native table hands Pod packets to user space with `queue flags bypass to 101` | `nft list table inet kindnet-network-policies` |
| nft shows a warning for rules it can't decode: `# Warning: XT target MASQUERADE not found` | `nft list ruleset` on the worker |
| kube-proxy runs in `iptables` mode on v1.36.1, so nftables mode is available | the kube-proxy ConfigMap |
| tproxy, masquerade and `numgen` load balancing work inside a netns | a throwaway netns on netlab-worker, then deleted |
| A real error to teach from: `dnat` in a postrouting chain gives `Error: Could not process rule: Operation not supported` | same netns |
| Flowtables fail here (`No such file or directory`) because the linuxkit kernel lacks the module, so they are mentioned but not built | same netns |
| Three different greps: ugrep 7.8.4 on the Mac, busybox in netshoot, GNU grep 3.11 on the node | `grep --version`, `readlink` |
| nft flags that matter for finding things: `-a -t -s -y -n -N -e -j -c -D -o` | `nft --help` on the node |

## How the reader learns, applied to a tool they want to make second nature

| Pattern | What it means here |
|---|---|
| 1 Map first | The ruleset is a tree. Teach it as a filesystem before writing any rule. Every lesson starts with `nft list tables` |
| 2 No "it just knows" | For every table: who wrote it, where it is kept (kernel memory, plus which file or program reloads it), and who reads it (the hook, or user space through a queue) |
| 3 Real output, every token | Every flag gets a reason. Every rule we write is shown back with `nft -a list chain`, real output |
| 4 Why this one | Every construct beats an obvious alternative in one sentence: a set instead of N rules, a vmap instead of a jump ladder, tproxy instead of redirect |
| 5 Low density | One construct per section. Lessons of 1,500 to 2,000 words. Split rather than grow |
| 6 No setup carried | One command restores the lab and its variables at the top of every lesson. No IP address is ever typed |
| 7 Only this chat | Every lesson works when pasted into chat: a diagram, real output, a short table |

## The method: seven rules that turn a tool into habit

1. **One grammar, no exceptions.** Every command is `nft VERB OBJECT ADDRESS [BODY]`. The address is always
   `family table [chain|set|map]`. It's taught in N02 and repeated, unchanged, in every lesson's first command.
2. **The `ls` ladder.** Looking is taught as moving down a filesystem, so the reader learns one movement
   instead of many commands:

   | Like | nft |
   |---|---|
   | `ls /` | `nft list tables` |
   | `ls dir` | `nft list table inet fw` |
   | `cat dir/file` | `nft list chain inet fw input` |
   | `find -type f` | `nft list chains` / `list sets` / `list maps` |
   | `ls -l` | `-a` (handles) and counters |
   | `ls` without file contents | `-t` (terse: hide set contents) |

   Rule: **narrow with nft first, then with grep.** nft cuts by object, grep cuts by text.
3. **Trace is the debugger, from lesson 3 on.** `meta nftrace set 1` plus `nft monitor trace` shows the real path a
   packet takes. After N03, every *Predict first* is checked with a trace, never by reasoning alone.
4. **Write files, load them atomically.** From N04 on, rules live in a `.nft` file with `define` and are loaded
   with `nft -c -f` (check) and then `nft -f` (apply). This is also how backup and restore work.
5. **Variables only.** Shell variables come from the live lab. nft variables come from `define` or `-D NAME=$VALUE`.
   Outputs show the real addresses from the run, with a note that yours will differ.
6. **Find it, spaced.** Every lesson ends with five *Find it* one-liners, each answered with one command. Two of them
   come from earlier lessons, so recall is mixed in. N17 is a timed, mixed set.
7. **Break it on purpose.** Each lesson causes one real failure and quotes its exact error or silence, for example the
   postrouting `dnat` error above or the lockout from a `policy drop` with no `ct state` rule.

Each lesson also ends with **"Where Kubernetes does this"**: a two-line look at the same construct on
netlab-worker. Part 4 is then recognition, not new material.

## The lab: one Pod that is a whole small network, on netlab

```
netlab (kindnet, Pods 10.244.0.0/16, Services 10.96.0.0/12)        namespace: nft
┌─ Pod nftlab (privileged, netshoot) ─────────────────────────┐
│  its own netns = "gw": the firewall / NAT / proxy box       │   eth0 = $WAN_IP (its Pod IP)
│   ├─ veth ─ netns admin  $ADMIN  ┐ LAN  $LAN_NET            │ ───────── cluster ─────────
│   ├─ veth ─ netns guest  $GUEST  ┘ (10.10.0.0/24)           │   be (agnhost x2): $BE_1 $BE_2
│   └─ veth ─ netns web    $WEB      DMZ $DMZ_NET (10.10.1.0/24)│   outside (netshoot): a caller
└─────────────────────────────────────────────────────────────┘   Service be: $SVC_BE
```

| Choice | Why this one |
|---|---|
| Rules go in the Pod's netns, not the node's | A mistake can't break netlab. Teardown is one `kubectl delete` |
| Inner netns inside the Pod | Fixed, known addresses. `ip netns exec admin …` is the same move as in Act IV |
| Real cluster Pods behind it | NAT and the reverse proxy work on real cluster traffic. agnhost's `/clientip` shows what source address arrived |
| `$WAN_IP` from the Downward API, `$BE_*` from a headless Service via `dig` | Nothing typed. Each value has a chain: EndpointSlice → CoreDNS → `dig` → variable |

Setup is one script delivered in a ConfigMap at `/lab`. It does three things: `setup.sh` builds the netns (and can be re-run safely), `vars.sh`
sets every variable, and `rc` adds the helpers `admin`, `guest` and `web`, each short for `ip netns exec <ns>`. Every lesson opens with:

```bash
# [mac]
export KUBECONFIG=$HOME/.kube/kind/config
command kubectl --context kind-netlab -n nft exec -it nftlab -- bash --rcfile /lab/rc
```

Shell tags gain a netns: `# [pod: nftlab]`, `# [pod: nftlab · netns admin]`, `# [node: netlab-worker]`.

## The course: 18 lessons in 6 parts

### Part 0: the map, before any rule

| # | Lesson | The wall (use case) | What the reader can do after |
|---|---|---|---|
| N00 | The lab and its variables | "Every command I copy has someone else's IP in it" | Rebuild the lab with one command and print every variable |
| N01 | The tree: ruleset, tables, chains, sets | "A node has 330 lines of rules. Where do I even start?" | Walk the `ls` ladder on netlab-worker. Name the 7 tables and the program that wrote each. Six families: where each sees packets |
| N02 | One grammar | Build the first table and a base chain, then delete one rule | `nft VERB OBJECT ADDRESS BODY`. Base chain vs regular chain. Handles (`-a`), `-e`, counters. Why an empty table catches nothing |
| N03 | Hooks, priorities and trace | "A packet vanishes and there are 7 tables. Which one dropped it?" | The hook map. Priority names (`raw` -300 … `srcnat` 100) and `-y`. Several base chains on one hook: `accept` passes to the next one, `drop` is final. Read kindnet's `dstnat + 5`. First `nft monitor trace` |

### Part 1: firewall

| # | Lesson | The wall | Builds |
|---|---|---|---|
| N04 | A host firewall that doesn't lock you out | Lock `web` down to SSH from admin and HTTP from anyone | `policy drop`, then the lockout (replies die). `ct state established,related`, `invalid drop`, loopback, ICMP. File workflow: `define`, `destroy table`, `nft -c -f`, `nft -f`, backup with `list ruleset >` |
| N05 | Sets and maps | 200 admin addresses, and one changes weekly | Named set with `flags interval`. `add/delete element` without touching rules. Anonymous sets. Concatenations `ip saddr . tcp dport`. `vmap` for zones. `-o` turns repeated rules into a set. Why: one lookup instead of N rules (the Act V kube-proxy limits case) |
| N06 | Rate limits, dynamic sets and logging | Someone hammers SSH | `limit rate`, `ct count over`, `add @bad { ip saddr timeout 10m }` from the packet path. `log group 1` read with `tcpdump -i nflog:1` (inside a netns the kernel log is not visible) |
| N07 | A router's firewall | LAN may go out, nothing may come in, guest may not reach the DMZ | The `forward` chain, zones by interface with `iifname vmap`, sysctl `ip_forward`. The difference between input and forward, shown by trace |

### Part 2: NAT

| # | Lesson | The wall | Builds |
|---|---|---|---|
| N08 | Source NAT | `admin` can't reach a real cluster Pod: the reply goes to 10.10.0.2, which the cluster can't route to | A `nat` chain at `srcnat`. `masquerade` vs `snat to $WAN_IP`. `/clientip` before and after. `conntrack -L` shows both tuples. Only the first packet goes through nat chains |
| N09 | Destination NAT and port forwarding | `outside` must reach the web server behind the box on `$WAN_IP:8080` | `dnat to $WEB:80` at `dstnat`, `redirect`. The break: `dnat` in postrouting. Hairpin NAT when `admin` uses the public address |
| N10 | Reverse proxy, L4: a load balancer | One address, two backends, and drain one without dropping anyone | `dnat to numgen inc mod 2 map { … }`, `jhash ip saddr` for stickiness, swap a map element atomically. Then an L7 proxy in python behind `redirect`, and why nft can't route by Host header. "You just built kube-proxy" |

### Part 3: proxy

| # | Lesson | The wall | Builds |
|---|---|---|---|
| N11 | Transparent forward proxy with redirect | Every outbound HTTP request from the LAN must go through an inspector | `redirect to :3128` on prerouting. Proxy reads `SO_ORIGINAL_DST`. The loop the proxy's own traffic causes, and `meta skuid` to exempt it (the sidecar pattern, UID 1337) |
| N12 | tproxy: keep the address | The proxy needs the original destination without rewriting it, and UDP too | `tproxy ip to :3128 meta mark set 1`, `ip rule fwmark 1 lookup 100`, `ip route add local 0/0 dev lo table 100`, `socket transparent`. Why tproxy over redirect in one sentence |

### Part 4: Kubernetes, seen through nft

| # | Lesson | The wall | Can find |
|---|---|---|---|
| N13 | Reading a node you didn't write | "Why does `nft list ruleset` warn me and drop the comments?" | Which tables iptables-nft wrote and why the warnings appear (`xt` compatibility). Grep by IP, because the comments are gone. kindnet's queue 101 and who reads it (kindnetd) |
| N14 | kube-proxy in nftables mode | The same Services, written natively | Switch netlab, then read `table ip kube-proxy`: map `service-ips` → `service-…` chain → `numgen random mod N vmap` → `endpoint-…` → `dnat`. Sets `cluster-ips`, `nodeport-ips`. Comments survive (`shop/db:…`), so grep works again. A Service's backends in one command |
| N15 | Trace a Service packet end to end | "The Pod can't reach the Service." Three causes, one tool | A trace table on the node matching `$CLIENT_POD_IP`. Watch kindnet, then kube-proxy, then forward, then masquerade. Three breaks: no endpoints (the `no-endpoint-services` reject), a policy drop (kindnet's queue verdict), wrong targetPort (DNAT fine, RST from the Pod). Ties to question 3 of the five debugging questions |
| N16 | Rules you won't see on the node | A Pod's traffic is redirected, but the node shows nothing | An init container with `NET_ADMIN` writes nft inside the Pod's netns (the Istio-init pattern). Find the Pod's netns from the node (`crictl inspectp` → netns path) and list its ruleset there |

### Part 5: second nature

| # | Lesson | What it is |
|---|---|---|
| N17 | The daily ten, and drills | One screen with the ten commands. A timed, mixed *Find it* set on a ruleset the reader didn't write. A broken `.nft` file with five bugs to find, using only the ladder and trace. Then `-j | jq` and `-t` for when grep stops being enough |

Total: about 18 lessons, around 30,000 words. These are planning figures. The real ones come from
`gen_figures.py` once the lessons are written.

## The grep thread: one or two flags per lesson, always on real nft output

| Lesson | grep | Its real job here |
|---|---|---|
| N01 | `grep word`, `-c`, `-n` | count the rules in a table, find a line |
| N02 | `-A`, `-B`, `-C` | the chain that holds a matching line, the handle next to a rule |
| N03 | `-E 'a\|b'` | hooks and priorities in one pass |
| N04 | `-v`, and `2>/dev/null` | drop noise. nft warnings go to stderr, so grep never sees them |
| N05 | `-F`, `-w` | a dot in a regular expression matches any character, so `10.244.2.3` also matches `10.244.253`. `-F` matches literally |
| N06 | `-o` | pull out only `packets [0-9]*` |
| N08 | `-i`, grep on `conntrack -L` | find one flow among hundreds |
| N10 | `-q`, `-m 1` | `if nft list … \| grep -q`: grep in a script |
| N13 | `-e` twice, `-r` | several patterns at once; search saved rulesets |
| N14 | `grep -o 'goto [^ ]*'`, then list that chain | find then list: the loop of grep and nft |
| N15 | `--line-buffered` on `nft monitor trace` | grep on a stream (GNU on the node, which is why trace runs there) |
| N17 | when to stop | `-j \| jq` once the question is about structure, not text |

**Where grep runs** gets its own box in N01: in `kubectl exec … -- nft list ruleset | grep x`, the pipe is on the Mac,
so the Mac's grep (ugrep) does the matching. Only the shared subset of flags is taught, and it works in all three greps.
`-P` is never used.

## Coverage check against the Red Hat "Getting started with nftables" chapter

| Red Hat topic | Where |
|---|---|
| Tables, chains, rules, families, priorities | N01–N03 |
| Scripts, `define`, `include`, comments, atomic load, backup and restore | N04 (plus `include` in N05) |
| Masquerade, SNAT, DNAT, redirect, port forwarding | N08, N09, N11 |
| Sets, verdict maps, concatenations | N05 |
| Limiting connections, dynamic sets | N06 |
| Counters, `monitor`, trace | N02, N03, N15 |
| Migrating from iptables | replaced by N13: read iptables-nft rules through nft. Nothing is translated or written |
| Flowtables | one paragraph in N07. They can't run on this kernel |

## How it fits the repository

- New top-level `nftables/`, published at `/nftables/` as its own section, like `exam-prep/`. The acts are not edited.
- Each lesson follows the course's lesson shape: the wall, by hand, *Predict first*, look, teardown, *Check yourself*,
  *You understand this when…*, New words, Where you are now. On top of that come *Find it* and *Where Kubernetes does this*.
- The harness and `gen_figures.py` are extended to check `nftables/`, so the shape, acronyms and shell tags are enforced.
- `reference/tools/nft.md` gains the ladder and the daily ten. A new `reference/tools/grep.md`.
- Every output comes from a run on netlab. Scratch experiments still go on dbglab. netlab is used for the recorded runs.
- Each lesson is reviewed by `lesson-reviewer`. The reader rereads it. Commit only when told.

## Build order

Wave 1: N00–N03, the map (the reader confirms the ladder feels like `ls` before going on). Wave 2: N04–N07. Wave 3:
N08–N12. Wave 4: N13–N16. Wave 5: N17 and the reference pages. Each wave: write → record → review → reread.

## Open decisions

| Decision | Options | Recommended |
|---|---|---|
| kube-proxy mode for N14–N16 | (a) switch netlab to nftables for those lessons and switch back at teardown; (b) leave it on nftables; (c) a separate kind cluster | (a). Act V's iptables outputs stay true, and only one cluster runs |
| Where the course lives | `nftables/` section, or Act XII in the main path | `nftables/` section, so the main path is untouched |
| L7 reverse proxy program | python in netshoot, or an nginx Pod | python: it's already in the image and short enough to show in full |
