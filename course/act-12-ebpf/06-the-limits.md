# The limits

Every lesson in this act ran its probes from a `kubectl debug node/` Pod with the `sysadmin` profile, or, like Beyla in lesson 05, as a privileged Pod in the node's namespaces: everything allowed. That made the lessons work, and it hid what the tools actually need.

Here is the situation. A `bpftrace` one-liner works on your laptop's cluster. A colleague runs the same line on theirs and gets an error, and on the company's cluster, the Pod that would run it is refused before it starts. Same tool, same line, three results.

> **Predict first —** commit to an answer for each.
> **(a)** An ordinary Pod, running as root, installs `bpftrace` and runs a one-liner. Does it work?
> **(b)** What is the least you could add to that Pod to make it work, short of `privileged`?
> **(c)** A probe prints a histogram of the `count` argument of the kernel function `vfs_read`. How does `bpftrace` know which argument is called `count`, and how big it is?

### The map: what a probe needs from the machine

| Need | Without it | Lesson |
|---|---|---|
| a capability to load programs: `CAP_BPF`, plus `CAP_PERFMON` for tracing | `Missing CAP_BPF capability` | this one |
| the kernel's tracing filesystem, `tracefs`, visible in the container | `Error reading events from /sys/kernel/tracing/available_events` | 01 |
| the kernel's type information, **BTF** | no typed arguments; only raw registers | this one |
| a binary built for the node's CPU | emulated, and some tools crash | this one |
| process IDs from the right namespace | a filter that matches nothing | Act XII diagnose drill 2 |

### The bench

The same `netlab` cluster. `tracer` makes a Pod on the last node with whatever capabilities you give it, and mounts the node's `tracefs` into it, so that the only difference between two Pods is their capabilities. Each Pod installs `bpftrace` and `bpftool`.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
kubectl get node $NODE -o jsonpath='{.status.nodeInfo.kernelVersion} {.status.nodeInfo.architecture}{"\n"}'
tracer() {   # name, capabilities to add, as a JSON list
  kubectl apply -f - <<EOF
apiVersion: v1
kind: Pod
metadata: {name: $1}
spec:
  nodeName: $NODE
  containers:
  - name: c
    image: nicolaka/netshoot
    command: ["sleep", "3600"]
    securityContext: {capabilities: {add: $2}}
    volumeMounts: [{name: tracing, mountPath: /sys/kernel/tracing}]   # the node's tracefs
  volumes: [{name: tracing, hostPath: {path: /sys/kernel/tracing}}]
EOF
}
tracer plain '[]'
tracer bpfcaps '["BPF", "PERFMON"]'
kubectl wait --for=condition=Ready pod/plain pod/bpfcaps --timeout=120s
kubectl exec plain -- apk add -q bpftrace bpftool
kubectl exec bpfcaps -- apk add -q bpftrace bpftool
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.)

```
7.0.14-linuxkit arm64
```

The node runs kernel 7.0.14 from Docker Desktop's virtual machine (`linuxkit`), on an `arm64` CPU.

### Capabilities: the least that works

`plain` has no capabilities added. Act X 01 decoded its `CapEff` line: the default set, with nothing for loading programs.

```bash
# [mac]
count='tracepoint:raw_syscalls:sys_enter { @calls = count(); } interval:s:1 { exit(); }'
kubectl exec plain -- sh -c "grep CapEff /proc/self/status; bpftrace -e '$count'" || true
```

```
CapEff:	00000000a80425fb
ERROR: Missing CAP_BPF capability, please run bpftrace as the root user.
command terminated with exit code 1
```

Root isn't enough. That answers (a): loading a program needs `CAP_BPF`, and the container runtime's default set doesn't include it. Now `bpfcaps`, which adds exactly two: `BPF`, to load programs and create maps, and `PERFMON`, to attach them to tracing points:

```bash
# [mac]
kubectl exec bpfcaps -- sh -c "grep CapEff /proc/self/status; bpftrace -e '$count'"
```

```
CapEff:	000000c0a80425fb
Attached 2 probes


@calls: 20196
```

It works, with no `privileged`, no host namespaces, and no `sysadmin` profile. `CapEff` grew by two bits. The new `c0` is the fifth byte from the right, which holds capabilities 32 to 39, and `0xc0` sets its top two bits, 6 and 7: capabilities 38, `PERFMON`, and 39, `BPF`. That answers (b): two capabilities and the node's `tracefs`. Those two are enough to load and attach your own programs, not to list everyone else's. Lesson 02's `bpftool prog show` walks the kernel's list of every program, and that needs `CAP_SYS_ADMIN`:

```bash
# [mac]
kubectl exec bpfcaps -- bpftool prog show
```

```
Error: can't get next program: Operation not permitted
command terminated with exit code 255
```

(This one output came from an identical scratch cluster.)

Two capabilities is still a lot. A program loaded with them can read any process's memory on the node through probes. So Pod Security's `baseline` level refuses exactly this Pod. Try it in a namespace that enforces `baseline` (Act X 03), with a server-side dry run that checks without creating anything:

```bash
# [mac]
kubectl create namespace locked
kubectl label namespace locked pod-security.kubernetes.io/enforce=baseline
kubectl get pod bpfcaps -o json | python3 -c "import json,sys; p=json.load(sys.stdin); print(json.dumps({'apiVersion':'v1','kind':'Pod','metadata':{'name':'bpfcaps','namespace':'locked'},'spec':{'containers':p['spec']['containers'],'volumes':p['spec']['volumes']}}))" \
  | kubectl apply --dry-run=server -f - 2>&1 || true
kubectl delete namespace locked
```

```
namespace/locked created
namespace/locked labeled
Error from server (Forbidden): error when creating "STDIN": pods "bpfcaps" is forbidden: violates PodSecurity "baseline:latest": non-default capabilities (container "c" must not include "BPF", "PERFMON" in securityContext.capabilities.add), hostPath volumes (volume "tracing")
namespace "locked" deleted
```

Both things the Pod needs are on `baseline`'s list of refusals: the two capabilities, and the `hostPath` volume that brings in `tracefs`. That's the company cluster in the situation above. On a cluster that enforces `baseline` everywhere, eBPF tools run only in namespaces someone has deliberately exempted, which is how Falco and Cilium are installed.

### BTF: how a probe knows the kernel's types

**BTF** (BPF Type Format) is a compact description of every type in the kernel, published by the kernel itself:

```bash
# [mac]
kubectl exec bpfcaps -- sh -c "ls -l /sys/kernel/btf/vmlinux; bpftool btf dump file /sys/kernel/btf/vmlinux format c | grep -A5 '^struct bpf_cgroup_dev_ctx {'"
```

```
-r--r--r--    1 root     root       6717727 Nov 28 00:25 /sys/kernel/btf/vmlinux
skipping /sys/kernel/btf/vmlinux (will be loaded as base)
struct bpf_cgroup_dev_ctx {
	__u32 access_type;
	__u32 major;
	__u32 minor;
};
```

6.7 MB describing the whole kernel. (`skipping … will be loaded as base` is `bpftool` noting that this file is the base every other type file builds on.) The struct it printed is the one lesson 02's device filter read: `access_type` at offset 0, `major` at 4, `minor` at 8, exactly the `r1 +0`, `r1 +4` and `r1 +8` in that dump. With BTF, a probe can use names instead of offsets. `fentry` is a probe on a kernel function, like a kprobe, that uses BTF to give each argument its name and type:

```bash
# [mac]
kubectl exec bpfcaps -- bpftrace -e 'fentry:vfs_read { @bytes = hist(args.count); } interval:s:2 { exit(); }' | tail -14
```

```
Attached 2 probes
[8, 16)              657 |@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@                |
[16, 32)               1 |                                                    |
[32, 64)             704 |@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@             |
[64, 128)             38 |@@                                                  |
[128, 256)             2 |                                                    |
[256, 512)             5 |                                                    |
[512, 1K)            546 |@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@                      |
[1K, 2K)              25 |@                                                   |
[2K, 4K)             794 |@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@        |
[4K, 8K)             938 |@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@|
[8K, 16K)             30 |@                                                   |
[16K, 32K)            18 |                                                    |
[32K, 64K)           403 |@@@@@@@@@@@@@@@@@@@@@@                              |
```

That answers (c). `args.count` is the number of bytes each `vfs_read` call asked for, and `bpftrace` knew its name and size from BTF. `hist()` sorts them into powers of two. Without BTF, a kprobe sees only registers: `arg2` is "the third argument", and you would have to know from the kernel's source that it is a byte count. Kernels from before about 2020 often ship without BTF, and that is a common reason a one-liner from a blog fails.

### The image: built for the node's CPU

The image you will often find first when you search for `bpftrace`, `quay.io/iovisor/bpftrace`, is built only for `amd64`. On this `arm64` node, Docker Desktop runs it under emulation (Rosetta). Try it as a node debug Pod:

```bash
# [mac]
kubectl debug node/$NODE --profile=sysadmin --image=quay.io/iovisor/bpftrace:latest -- sleep 3600 >/dev/null
sleep 5; X86=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $X86 --timeout=180s
kubectl exec $X86 -- uname -m
kubectl exec $X86 -- pgrep -f kubelet 2>&1 | head -3 || true
```

```
x86_64
assertion failed [true_path_length_other >= 0]: true_path_length_other underflowed!
(ThreadContextFcntl.cpp:179 is_rosetta_process)
 command terminated with exit code 133
```

The container believes it is on `x86_64`, and `pgrep`, reading other processes on the node, crashes inside the emulator. On a machine without an emulator, the image wouldn't start at all. That's why this act installs Alpine's own `arm64` package of `bpftrace` instead: always check which CPU an image was built for before blaming the tool.

### What this cannot settle

- **Which kernel features you have.** BTF is one; newer probe types and helpers arrive with each kernel version. `bpftool feature probe kernel` lists what a given kernel supports.
- **Who should have these capabilities.** That's a policy decision about your cluster. This lesson measured the minimum; it didn't decide who gets it.

### Tear it down

```bash
# [mac]
kubectl delete pod plain bpfcaps
kubectl delete $X86
kubectl get all
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why did root in an ordinary Pod not get to run `bpftrace`?
> 2. Which two capabilities were enough, and what does each allow?
> 3. Why does Pod Security's `baseline` refuse that Pod, and which two things in it does it object to?
> 4. What is BTF, and what does it let `fentry:vfs_read` do that a plain kprobe can't?
> 5. An eBPF image works on a colleague's laptop and crashes on yours. Name two of this lesson's causes it could be.

> **You understand this when you can** run `bpftrace` with the least privilege it needs, and say why `baseline` refuses even that; use BTF to probe a kernel function by its arguments' names; and list what a node must provide before an eBPF tool can work on it.

**New words:** BTF · CAP_BPF

**Where you are now:** you know what a node, a Pod and an image must provide before an eBPF tool can run, and how to check each when one fails.

**Which raises:** that's the end of the act. Act XI's map of [what you can see, and from where](../act-11-observability/levels.md) now has this act's rows: the interface, the datapath and auto-instrumentation. **For any question about a running system, can you name the level where its answer exists, the tool that reads it there, and what that tool can't see?**

---

↑ **[Act XII overview](README.md)** · Prev: **[Watching an app without touching it](05-watching-an-app-without-touching-it.md)** · Next: **[Test yourself](test-yourself.md)** →
