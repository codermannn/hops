# What got loaded

Lesson 01 loaded a program into the kernel, counted with it, and took it away. Other tools do the same and never take theirs away: Act X's Falco loaded its programs when it started and kept them running.

Here is the situation. A security review asks a simple question about a node: "What is running inside this kernel that you didn't install?" The team can list Pods, containers and processes. Nobody can list what has been loaded *into the kernel itself*, so nobody can answer.

> **Predict first —** commit to an answer for each.
> **(a)** A kind node has run nothing but the cluster itself. How many eBPF programs are loaded in its kernel: none, a handful, or over a hundred?
> **(b)** A container may open `/dev/null` but not the node's disk. Where is that rule kept, and what checks it?
> **(c)** You hand the kernel a program that returns without setting its return value. What happens?

### The map: what the kernel keeps, and how to list it

| Thing | What it is | List it with |
|---|---|---|
| **BPF program** | instructions the kernel runs at one hook (BPF is Berkeley Packet Filter, the packet filter eBPF grew out of; the tools still use the short name) | `bpftool prog show` |
| **BPF map** | a table the program reads and writes, which lives in the kernel | `bpftool map show` |
| an attachment | which hook a program runs at: a cgroup, a kernel function, an interface | `bpftool cgroup tree`, `bpftool net show` |
| the **verifier** | the part of the kernel that reads a program before it may run | its log, when a program is loaded |

**`bpftool`** is the kernel project's own tool for all four. Programs and maps live in the kernel, not in a process, so they show up on no list of Pods or processes.

### The bench

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p loaded && cd loaded
cat >| load.py <<'EOF'
import ctypes, struct, platform

BPF_PROG_LOAD = 5                     # the bpf() command that hands a program to the kernel
SOCKET_FILTER = 1                     # a program type that needs nothing attached to load
NR_BPF = {"aarch64": 280, "x86_64": 321}[platform.machine()]   # bpf()'s system call number

def insn(op, dst=0, src=0, off=0, imm=0):   # one 8-byte instruction, as bpftool's dump shows them
    return struct.pack("<BBhi", op, (src << 4) | dst, off, imm)

def load(name, code):
    log = ctypes.create_string_buffer(4096)
    lic = ctypes.create_string_buffer(b"GPL")
    prog = ctypes.create_string_buffer(code)
    attr = struct.pack("<IIQQIIQ", SOCKET_FILTER, len(code) // 8, ctypes.addressof(prog),
                       ctypes.addressof(lic), 1, len(log), ctypes.addressof(log))
    attr = ctypes.create_string_buffer(attr, 128)
    fd = ctypes.CDLL(None, use_errno=True).syscall(NR_BPF, BPF_PROG_LOAD, attr, 128)
    print(f"{name}: {'loaded' if fd >= 0 else 'REFUSED, errno ' + str(ctypes.get_errno())}")
    print("  verifier says:", log.value.decode().strip().replace("\n", "\n                 "))

load("set r0, then exit", insn(0xb7, dst=0, imm=0) + insn(0x95))   # r0 = 0; exit
load("exit without setting r0", insn(0x95))                          # exit, r0 never written
EOF
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
kubectl run probe --image=nicolaka/netshoot --overrides="{\"spec\":{\"nodeName\":\"$NODE\"}}" -- sleep 3600
kubectl wait --for=condition=Ready pod/probe --timeout=120s
kubectl debug node/$NODE --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1); kubectl wait --for=condition=Ready $DBG --timeout=120s >/dev/null
kubectl exec $DBG -- sh -c 'apk add -q bpftrace bpftool && mount -t tracefs tracefs /sys/kernel/tracing'
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.) `probe` is an ordinary Pod on the last node, so that there's a container to look at. The debug Pod on the same node gets `bpftrace` and `bpftool` as in lesson 01. `load.py` is for the last section.

### Everything that's loaded

Count the node's programs by type:

```bash
# [mac]
kubectl exec $DBG -- sh -c "bpftool prog show | grep -oE '^[0-9]+: [a-z_]+' | awk '{print \$2}' | sort | uniq -c | sort -rn"
```

```
     92 cgroup_device
      7 cgroup_skb
      2 lsm
      2 kprobe
```

**103 programs**, on a node where nobody in this course has loaded one. That answers (a). Most of them, 92, are `cgroup_device`: programs attached to a cgroup that decide which devices its processes may open. Then `cgroup_skb` (checks on packets entering or leaving a cgroup), `lsm` (security checks, Linux Security Module hooks) and `kprobe` (lesson 01's kind).

Now by name, which says more about who loaded them:

```bash
# [mac]
kubectl exec $DBG -- sh -c "bpftool prog show | grep -E '^[0-9]+:' | awk '{print \$2, \$4}' | sort | uniq -c | sort -rn"
```

```
     44 cgroup_device sd_devices
     41 cgroup_device b2c0b2c5432dcbd0
      7 cgroup_device b1e4e8bab2078b38
      3 cgroup_skb sd_fw_ingress
      3 cgroup_skb sd_fw_egress
      1 lsm socket_create
      1 lsm socket_connect
      1 kprobe kprobe_mmap
      1 kprobe kprobe__oom_kill_process
      1 cgroup_skb egress
```

Every program has a **tag**, a fingerprint of its instructions, and where a program has no name the `awk` above printed its tag in the name's place. So 41 programs with the tag `b2c0b2c5432dcbd0` are 41 copies of exactly the same instructions. Two names point at the loaders:

- `sd_` is **systemd**, which a kind node runs as its first process (Act VI 02b). It gives each unit a device filter (`sd_devices`) and, where a unit asks for one, a small firewall (`sd_fw_ingress`, `sd_fw_egress`). A container is a unit too: kind's kubelet uses systemd to manage cgroups, so runc asks systemd to make a `.scope` unit for each container, and systemd adds its filter to it.
- The unnamed `cgroup_device` programs are **runc**'s: one for each container, built from that container's device list. Containers with the same list get the same instructions, hence the shared tags.

That leaves the five with names like `egress`, `socket_connect` and `kprobe__oom_kill_process`. Ask when each was loaded, when the machine started, and when this node was created:

```bash
# [mac]
kubectl exec $DBG -- sh -c "bpftool prog show | awk '/^[0-9]+:/ {n=\$4} /loaded_at/ {print n, \$2}' | grep -E '^(egress|socket_connect|socket_create|kprobe_mmap|kprobe__oom_kill_process) '"
kubectl exec $DBG -- sh -c 'uptime -s'
kubectl get node $NODE -o jsonpath='{.metadata.creationTimestamp}{"\n"}'
```

```
egress 2026-11-24T02:33:20+0000
kprobe__oom_kill_process 2026-11-24T02:33:20+0000
socket_connect 2026-11-24T02:33:20+0000
socket_create 2026-11-24T02:33:20+0000
kprobe_mmap 2026-11-24T02:33:20+0000
2026-11-24 02:33:19
2026-11-24T02:34:53Z
```

All five were loaded at 02:33:20, one second after the Docker virtual machine booted, and a minute and a half before the kind node existed. They are Docker Desktop's own programs, loaded by its virtual machine at start: a cluster on this laptop runs on a kernel that already had programs in it.

### A container's devices are a program

Take `probe`. Its Pod's unique ID (UID) appears in its cgroup's path, with dashes turned into underscores (Act XI 01 met this path beside the log directory). List what is attached to those cgroups:

```bash
# [mac]
UID_=$(kubectl get pod probe -o jsonpath='{.metadata.uid}' | tr - _)
echo "probe's Pod UID, as the cgroup path writes it: $UID_"
kubectl exec $DBG -- sh -c "bpftool cgroup tree | awk '/^\\// {f=0} /pod$UID_/ {f=1} f'"
```

```
probe's Pod UID, as the cgroup path writes it: 87110223_d971_45d9_84ef_04e3700e78e0
/sys/fs/cgroup/kubelet.slice/kubelet-kubepods.slice/kubelet-kubepods-besteffort.slice/kubelet-kubepods-besteffort-pod87110223_d971_45d9_84ef_04e3700e78e0.slice/cri-containerd-d9a946fd107d12c18a29d2319021c39906d879f379e5d20d370feb07d0745eec.scope
    3368     cgroup_device   multi           sd_devices                     
    3372     cgroup_device   multi                                          
/sys/fs/cgroup/kubelet.slice/kubelet-kubepods.slice/kubelet-kubepods-besteffort.slice/kubelet-kubepods-besteffort-pod87110223_d971_45d9_84ef_04e3700e78e0.slice/cri-containerd-3b414c327706d90f7e0933d288771f366001db5db41c60dab5552e18021cbcfe.scope
    3373     cgroup_device   multi           sd_devices                     
    3377     cgroup_device   multi                                          
```

Two containers (`probe` itself, and the Pod's pause container from Act V 02), and on each cgroup two `cgroup_device` programs: `sd_devices` from systemd, and an unnamed one from `runc`, which built it from the container's device list. `multi` means a cgroup may have several programs on the same hook. Every time a process in that cgroup opens a device, the kernel runs both, and the open succeeds only if they allow it. That answers (b): **a container's device allowlist is not a file the kernel reads; it is a program the kernel runs.** Look at its first instructions:

```bash
# [mac]
ID=$(kubectl exec $DBG -- sh -c "bpftool cgroup tree | awk '/^\\// {f=0} /pod$UID_/ {f=1} f && /cgroup_device/ {print \$1}' | tail -1")
kubectl exec $DBG -- sh -c "bpftool prog dump xlated id $ID | head -14"
```

```
   0: (61) r2 = *(u32 *)(r1 +0)
   1: (54) w2 &= 65535
   2: (61) r3 = *(u32 *)(r1 +0)
   3: (74) w3 >>= 16
   4: (61) r4 = *(u32 *)(r1 +4)
   5: (61) r5 = *(u32 *)(r1 +8)
   6: (55) if r2 != 0x1 goto pc+5
   7: (bc) w1 = w3
   8: (54) w1 &= 1
   9: (5d) if r1 != r3 goto pc+2
  10: (b4) w0 = 1
  11: (95) exit
  12: (55) if r2 != 0x2 goto pc+5
  13: (bc) w1 = w3
```

This is the program as the kernel holds it, one instruction per line. `r1` points at the request: the device type and access in the first word (split by the `&= 65535` and `>>= 16`), then the major and minor numbers. Each `if … goto` is a test (`0x1` is a block device, `0x2` a character device), and `w0 = 1; exit` means "allow". The rest of the program is one such test per allowed device, then a final "deny".

### Load one, and find it

Start lesson 01's kind of counter in the background, and look for it:

```bash
# [mac]
kubectl exec $DBG -- sh -c "bpftrace -e 'kprobe:vfs_read { @reads[comm] = count(); }' >/dev/null 2>&1 & echo \$! > /tmp/bt.pid"
sleep 4
kubectl exec $DBG -- sh -c "bpftool prog show name kprobe_vfs_read_1"
MAP=$(kubectl exec $DBG -- sh -c "bpftool map show | grep -E 'name AT_reads' | cut -d: -f1")
kubectl exec $DBG -- sh -c "bpftool map show id $MAP; bpftool map dump id $MAP | head -9"
kubectl exec $DBG -- sh -c 'kill -INT $(cat /tmp/bt.pid)'
sleep 3
kubectl exec $DBG -- sh -c "bpftool prog show name kprobe_vfs_read_1 || echo gone"
```

```
3402: kprobe  name kprobe_vfs_read_1  tag 3f78ed97ad2799cd  gpl
	loaded_at 2026-11-28T01:16:25+0000  uid 0
	xlated 736B  jited 536B  memlock 4096B  map_ids 738,740,741,737
	btf_id 233
737: percpu_hash  name AT_reads  flags 0x0
	key 16B  value 8B  max_entries 4096  memlock 688960B
	btf_id 233
[{
        "key": [107,117,98,101,45,97,112,105,115,101,114,118,101,114,0,0
        ],
        "values": [{
                "cpu": 0,
                "value": 113
            },{
                "cpu": 1,
                "value": 162
gone
```

`bpftrace` turned your one line into a `kprobe` program named after its probe, and a map named after `@reads`. The map is a `percpu_hash`: one copy of every counter for each CPU, so that no two CPUs ever wait for each other to add one. The key is the process name as bytes (`107,117,98,101,45,…` spells `kube-apiserver`), and `bpftrace` adds the CPUs' values together when it prints. When it stopped, both the program and its map were gone. A program lives as long as something holds it: a process with a file descriptor to it, an attachment to a hook, or a pin in the BPF filesystem. `bpftrace` held only file descriptors, so its programs went with it. runc exits right after starting a container, but its device filters stay, because they are attached to the container's cgroup. (The program's other three `map_ids` are `bpftrace`'s own working maps: constants, scratch data and a ring buffer for output.)

### The verifier

Every program you've seen passed the **verifier** before it ran. To watch it decide, hand it two programs directly, with the `bpf()` system call, which is what `bpftrace` and `runc` use too. `load.py` builds each one from raw 8-byte instructions, the same instructions the dump above showed:

- `r0 = 0; exit`: set the return value, then return.
- `exit`: return without setting it.

Loading a program of most types needs the `CAP_BPF` capability (capabilities are Act X 01's), so the Pod is privileged:

```bash
# [mac]
kubectl create configmap loader --from-file=load.py
kubectl apply -f - <<'EOF'
apiVersion: v1
kind: Pod
metadata: {name: loader}
spec:
  restartPolicy: Never
  containers:
  - name: c
    image: python:3.12-slim
    command: ["python3", "/app/load.py"]
    securityContext: {privileged: true}   # loading a program needs CAP_BPF; privileged has it
    volumeMounts: [{name: app, mountPath: /app}]
  volumes: [{name: app, configMap: {name: loader}}]
EOF
until kubectl get pod loader -o jsonpath='{.status.phase}' | grep -qE 'Succeeded|Failed'; do sleep 2; done
kubectl logs loader
```

```
set r0, then exit: loaded
  verifier says: processed 2 insns (limit 1000000) max_states_per_insn 0 total_states 0 peak_states 0 mark_read 0
exit without setting r0: REFUSED, errno 13
  verifier says: 0: R1=ctx() R10=fp0
                 0: (95) exit
                 R0 !read_ok
                 processed 1 insns (limit 1000000) max_states_per_insn 0 total_states 0 peak_states 0 mark_read 0
```

That answers (c). The verifier walked every path through each program before letting it run. In the second, register `r0` is the return value, and on the only path it is read (by `exit`) without ever being written: `R0 !read_ok`. The load fails with error 13 (`EACCES`, which the verifier returns for every refusal, privileged or not), and the program never runs at all. The first line of its log is the state it started in: `r1` holds the context, the request the program was given, and `r10` points at its stack. Some checks apply to every program: no reading a register or memory it hasn't proven safe, and no path that can run forever, within a million processed instructions. Each program type adds its own rules, such as which kernel helpers it may call and which return values it may give. What the verifier proves is that a program can't crash or hang the kernel. It doesn't prove the program is harmless: lesson 06 shows what a tracing program may read.

### What this cannot show

- **What a program is for.** `bpftool` shows instructions, maps and attachments. Why a program exists needs its source, or knowing who loaded it.
- **Programs pinned or attached elsewhere.** Network programs on interfaces are listed by `bpftool net show`; planned lesson 03 reads them.
- **Without privilege.** Listing every program and map on the node needs `CAP_SYS_ADMIN`; `CAP_BPF` alone is refused (lesson 06 shows it). Lesson 06 is about who has those.

### Tear it down

```bash
# [mac]
kubectl delete $DBG pod/probe pod/loader
kubectl delete configmap loader
kubectl get all
cd .. && rm -rf loaded
```

Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Name two kinds of eBPF program already loaded on a fresh kind node, and who loaded them.
> 2. Where is a container's device allowlist checked, and how did you find it?
> 3. Why is a `bpftrace` map a `percpu_hash`, and what does `bpftrace` do with the per-CPU values?
> 4. Why did the kernel refuse `exit` on its own?
> 5. Why do programs and maps not show up in `ps` or `kubectl get pods`?

> **You understand this when you can** list every eBPF program and map on a node and say which component loaded each kind; find the program that enforces a container's device rules and read its first tests; and explain what the verifier checks before a program may run.

**New words:** BPF program · BPF map · verifier · bpftool

**Where you are now:** you can answer "what is running inside this kernel that you didn't install?", and you know why the kernel is willing to run it.

**Which raises:** every program here ran at a hook in the kernel. Act XI 06d left one row of its map for this act: plain text that exists only inside a process, before its TLS library encrypts it. **Can a probe stop at a function in a program, rather than in the kernel, and read it there?**

---

↑ **[Act XII overview](README.md)** · Prev: **[Watching without stopping](01-watching-without-stopping.md)** · Next: **[Reading it before it is encrypted](02b-reading-it-before-it-is-encrypted.md)** →
