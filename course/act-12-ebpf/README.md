# Act XII — eBPF, opened

Four times already this course has used eBPF without opening it. Cilium forwards Pod traffic with it (Act V 04b named it; Act X 09 ran it). Falco watched system calls with it (Act X). Act I 03 promised a near-free way to watch a program "from inside the kernel". And Act XI kept arriving at the same boundary: everything it could see, it saw from outside a process, in counts, traces and packets.

This act opens the mechanism. It is written for people who operate clusters, not people who write kernel code: there is no C, and every program is either one line of `bpftrace` or something another tool loaded.

## The idea that holds the act together

**An eBPF program is a small program the kernel agrees to run at a point you name, after checking that it can't crash or hang the kernel.** Three things follow from that sentence, and each lesson measures one of them:

| Part of the sentence | What it means for you | Lesson |
|---|---|---|
| "runs at a point you name" | you can watch, count or decide at a system call, a kernel function, a packet's arrival | 01, 03 |
| "the kernel agrees … after checking" | a verifier reads every program before it may run; it is why this is safe enough for production | 02 |
| "a small program" | it keeps its results in maps, tables that live in the kernel and that you can read | 02, 04 |

## The lab

The same two-node `kind` cluster. Most probes run from a `kubectl debug node/` Pod with the `sysadmin` profile (Act V 08d), into which `bpftrace` and `bpftool` are installed with `apk add`; lesson 06 finds the least privilege that works instead. Each lesson removes what it creates.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.)

## The lessons — read in this order

- **01 · [Watching without stopping](01-watching-without-stopping.md)** — `strace` more than doubles a busy server's request time; `bpftrace` counts the same 52,000 `read()` calls at no measurable cost, because it runs inside the call instead of stopping the process.
- **02 · [What got loaded](02-what-got-loaded.md)** — a fresh cluster already runs over a hundred eBPF programs nobody in the course installed; one of them is every container's device allowlist. Load your own and watch it appear, then hand the verifier a program it refuses.
- **02b · [Reading it before it is encrypted](02b-reading-it-before-it-is-encrypted.md)** — a uprobe on OpenSSL's `SSL_write_ex` prints a vendor agent's HTTPS request, API key and all, with no key and no change to the agent; it reads every process using the same library file, and nothing in a statically linked Go program.
- **06 · [The limits](06-the-limits.md)** — root in an ordinary Pod can't run `bpftrace`; two capabilities can, and Pod Security's `baseline` refuses even those; BTF turns a kernel function's arguments into names; an `amd64` image crashes under emulation on an `arm64` node.
- **Planned, between 02b and 06:** 03 · a packet dropped before `iptables` sees it (XDP) · 04 · Cilium's datapath opened · 05 · watching an app without touching it (Beyla). Until they're written, 06 follows 02b.

## What breaks here

**A filter that matches nothing.** A kind node is a container with its own process namespace, so the process ID you find on the node is not the number the kernel's probes see.

**A probe with nowhere to attach.** A debug container doesn't see the kernel's tracing filesystem until you mount it, and `bpftrace` stops before attaching anything, unable to read the list of probe points.

> **The question to carry through this act:** which program in this kernel is watching or deciding, who loaded it, and what would it cost to know?

---

↑ **[Course overview](../README.md)** · Prev: **[Act XI — Knowing before someone tells you](../act-11-observability/README.md)** · Next: **[Watching without stopping](01-watching-without-stopping.md)** →
