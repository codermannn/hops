# A packet dropped before iptables sees it

Here is the situation. A machine on your nodes' network is flooding one of them with junk UDP packets: a broken load test, or worse. Someone added the obvious rule, `iptables -I INPUT -s <that machine> -j DROP`, and its counter climbs with every packet, so the drop works. The node's CPU is still busy. A dropped packet still costs something, and you need to know how much, where, and whether it could be dropped for less.

Act IV 03 drew the chains a packet walks through `iptables`. This lesson measures what a rule's position costs, then drops the packet where `iptables` never sees it.

> **Predict first —** commit to an answer for each.
> **(a)** The rule in `INPUT` drops every packet of the flood. Of the kernel's IPv4 work per packet, how much does it save?
> **(b)** Is there anywhere to drop a packet before the first `iptables` table runs?
> **(c)** `tcpdump` on the node during the flood: does it see the packets `iptables` drops? Would it see packets dropped earlier still?

### The map: where a packet can be stopped

```
 network card's driver ── XDP, native mode: before the kernel has a record of the packet
        │
 the kernel builds its record of the packet (skb)
        │
        ├── XDP, generic mode
        ├── tcpdump's copy
        ├── tc, the traffic-control layer (lesson 04)
        │
 ip_rcv: the function where the IPv4 layer starts
        ├── PREROUTING: raw ── conntrack ── mangle ── nat
        ├── the routing decision
        └── INPUT: mangle ── filter ── nat ── the socket
```

**skb** (socket buffer, `sk_buff`) is the kernel's record of one packet: the bytes, plus which interface, which connection and which rules have touched it. Building it is work, and every step below it is more.

| Stop it at | Runs | Lesson |
|---|---|---|
| `INPUT` filter | after conntrack and routing | Act IV 03 |
| `raw` `PREROUTING` | the first `iptables` table, before conntrack | Act IV 03 |
| **XDP** (eXpress Data Path) | before the IPv4 layer, per interface | this one |

### The bench

The same `netlab` cluster. `flooder` is a plain Docker container on kind's network, outside the cluster, like another machine on the same LAN. `flood.py` sends 18-byte UDP packets to port 9 as fast as Python can: tiny, so that the cost per packet is what shows, and to the old "discard" port, where nothing listens. A debug Pod on the last node gets `bpftrace`, `bpftool` and Python, as in lesson 02, and mounts the kernel's tracing and eBPF filesystems. A `kubectl debug node/` Pod shares the node's network namespace (Act V 08d), so the `iptables` rules, `eth0` and `sysctl` settings below are the node's own, not the Pod's.

```bash
# [mac]
export KUBECONFIG="${TMPDIR:-/tmp}/act12.kubeconfig"
kind get kubeconfig --name netlab >| "$KUBECONFIG"
mkdir -p before-iptables && cd before-iptables
cat >| flood.py <<'EOF'
import socket, sys, time
target, seconds = sys.argv[1], float(sys.argv[2])
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
junk, sent, end = b"x" * 18, 0, time.time() + seconds
while time.time() < end:
    for _ in range(1000):
        s.sendto(junk, (target, 9))
    sent += 1000
print(f"sent {sent:,} packets in {seconds:.0f} s")
EOF
cat >| xdp.py <<'EOF'
import ctypes, os, platform, socket, struct, sys

BPF_PROG_LOAD, BPF_OBJ_PIN = 5, 6          # bpf() commands: load a program, give it a file name
XDP = 6                                     # the program type that runs on a packet's arrival
NR_BPF = {"aarch64": 280, "x86_64": 321}[platform.machine()]
libc = ctypes.CDLL(None, use_errno=True)

def insn(op, dst=0, src=0, off=0, imm=0):  # one 8-byte instruction
    return struct.pack("<BBhi", op, (src << 4) | dst, off, imm)

def program(source, bounds_check=True):
    src = struct.unpack("<i", socket.inet_aton(source))[0]   # the address as it sits in the packet
    code = [
        insn(0x61, dst=2, src=1, off=0),        # r2 = start of the packet
        insn(0x61, dst=3, src=1, off=4),        # r3 = end of the packet
        insn(0xbf, dst=4, src=2),               # r4 = start ...
        insn(0x07, dst=4, imm=34),              #      ... + 14 (Ethernet) + 20 (IPv4)
        insn(0x2d, dst=4, src=3, off=6),        # if that runs past the end: pass
        insn(0x69, dst=5, src=2, off=12),       # r5 = Ethernet type (bytes 12-13)
        insn(0x55, dst=5, imm=0x0008, off=4),   # if not IPv4 (0x0800): pass
        insn(0x61, dst=5, src=2, off=26),       # r5 = IPv4 source address (bytes 26-29)
        insn(0x56, dst=5, imm=src, off=2),      # if it isn't the flooder: pass
        insn(0xb7, dst=0, imm=1),               # return XDP_DROP
        insn(0x95),
        insn(0xb7, dst=0, imm=2),               # pass: return XDP_PASS
        insn(0x95),
    ]
    if not bounds_check:
        del code[2:5]                           # read the headers without checking they exist
    return b"".join(code)

def bpf(cmd, attr):
    buf = ctypes.create_string_buffer(attr, 128)
    return libc.syscall(NR_BPF, cmd, buf, 128)

def load(code, name=b"drop_flood"):
    log = ctypes.create_string_buffer(8192)
    lic = ctypes.create_string_buffer(b"GPL")
    prog = ctypes.create_string_buffer(code)
    attr = struct.pack("<IIQQIIQII16s", XDP, len(code) // 8, ctypes.addressof(prog),
                       ctypes.addressof(lic), 1, len(log), ctypes.addressof(log), 0, 0, name)
    fd = bpf(BPF_PROG_LOAD, attr)
    return fd, log.value.decode().strip()

if __name__ == "__main__":
    source, pin = sys.argv[1], sys.argv[2]
    fd, log = load(program(source, bounds_check=(pin != "--no-bounds-check")))
    if fd < 0:
        print(f"REFUSED, errno {ctypes.get_errno()}\n" + "\n".join(log.splitlines()[-4:]))
        sys.exit(1)
    path = ctypes.create_string_buffer(pin.encode())
    if bpf(BPF_OBJ_PIN, struct.pack("<QI", ctypes.addressof(path), fd)) < 0:
        sys.exit(f"pin failed, errno {ctypes.get_errno()}")
    print(f"loaded and pinned at {pin}")
EOF
NODE=$(kubectl get nodes -o jsonpath='{.items[-1:].metadata.name}')
NODEIP=$(kubectl get node $NODE -o jsonpath='{.status.addresses[0].address}')
docker run -d --name flooder --network kind nicolaka/netshoot sleep 3600 >/dev/null
docker cp flood.py flooder:/flood.py
FLOODER=$(docker inspect -f '{{.NetworkSettings.Networks.kind.IPAddress}}' flooder)
kubectl debug node/$NODE --profile=sysadmin --image=nicolaka/netshoot -- sleep 3600 >/dev/null
sleep 5; DBG=$(kubectl get pods -o name | grep node-debugger | tail -1)
kubectl wait --for=condition=Ready $DBG --timeout=120s >/dev/null
kubectl exec $DBG -- sh -c 'apk add -q bpftrace bpftool python3 && mount -t tracefs tracefs /sys/kernel/tracing && mount -t bpf bpf /sys/fs/bpf'
kubectl cp xdp.py ${DBG#pod/}:/tmp/xdp.py
echo "node $NODE is $NODEIP; the flooder is $FLOODER"
```

(`>|` overwrites a file even when the shell's `noclobber` setting would refuse.) The outputs below came from a run in a namespace called `hops-verify`, where even `service/kubernetes` isn't listed; in `default` it is.

```
node netlab-worker is 172.19.0.3; the flooder is 172.19.0.5
```

`xdp.py` is for the XDP section.

### What a drop costs, by hand

Every IPv4 packet the node receives enters the IPv4 layer through one kernel function, `ip_rcv`, and every `iptables` table runs inside it. So time `ip_rcv`: `fentry` and `fexit` fire as it starts and as it returns, like lesson 01's kprobe but cheaper (lesson 06 shows what makes them possible), and the difference is the IPv4 work for one packet, including every rule it meets. The start time is kept per CPU (`@s[cpu]`), because a CPU finishes one packet's `ip_rcv` before it starts the next. The rest: `nsecs` is the time in nanoseconds, `avg()` a running average, the casts silence a warning, `interval:s:6` stops after the `sleep 2` (time to attach) plus the three-second flood, `END { clear(@s) }` keeps leftover start times out of the printout, and `-q` drops the `Attaching` line.

First with no rule at all, for a baseline:

```bash
# [mac]
T='fentry:ip_rcv { @s[cpu] = nsecs; } fexit:ip_rcv /@s[cpu]/ { @calls = count(); @ns = avg((int64)nsecs - (int64)@s[cpu]); @s[cpu] = 0; } interval:s:6 { exit(); } END { clear(@s); }'
kubectl exec $DBG -- bpftrace -q -e "$T" &
sleep 2; docker exec flooder python3 /flood.py $NODEIP 3; wait
```

```
sent 1,242,000 packets in 3 s


@calls: 1244777
@ns: 736
```

About 735 nanoseconds a packet, 1.2 million times in three seconds. With no rule, the kernel looks for a socket on port 9 and finds none. Now the rule from the situation, in `INPUT`:

```bash
# [mac]
kubectl exec $DBG -- iptables -I INPUT -s $FLOODER -j DROP
kubectl exec $DBG -- bpftrace -q -e "$T" &
sleep 2; docker exec flooder python3 /flood.py $NODEIP 3; wait
kubectl exec $DBG -- iptables -L INPUT -v -x -n | head -3
kubectl exec $DBG -- iptables -D INPUT -s $FLOODER -j DROP
```

```
sent 1,362,000 packets in 3 s


@calls: 1364737
@ns: 541
Chain INPUT (policy ACCEPT 4901317 packets, 3008958977 bytes)
    pkts      bytes target     prot opt in     out     source               destination         
 1362000 62652000 DROP       all  --  *      *       172.19.0.5           0.0.0.0/0           
```

The rule's counter matches the flooder's count exactly, so every packet was dropped. (Its bytes count 46 a packet: 18 of data, 8 of UDP header, 20 of IPv4 header.) Each one still cost about 540 nanoseconds, three quarters of the baseline: 1.36 million packets at 541 nanoseconds is about 0.74 seconds of CPU in three seconds, a quarter of one CPU spent on packets that are thrown away. That answers (a): the rule saves about a quarter. By the time a packet reaches `INPUT`, the kernel has already run `raw`, looked it up in conntrack, run `mangle` and made the routing decision, so the drop saves only the last steps: the socket lookup and the error.

The same drop, one table earlier. `raw` runs before conntrack, at the very first hook:

```bash
# [mac]
kubectl exec $DBG -- iptables -t raw -I PREROUTING -s $FLOODER -j DROP
kubectl exec $DBG -- bpftrace -q -e "$T" &
sleep 2; docker exec flooder python3 /flood.py $NODEIP 3; wait
```

```
sent 1,698,000 packets in 3 s


@calls: 1700936
@ns: 147
```

Under 150 nanoseconds, a fifth of the baseline. The cost of a drop is the work done before it. And look at what `tcpdump` sees while `raw` is dropping everything:

```bash
# [mac]
kubectl exec $DBG -- timeout 4 tcpdump -ni eth0 -c 100000 src $FLOODER 2>&1 | grep -E 'captured|received' &
sleep 1; docker exec flooder python3 /flood.py $NODEIP 1 >/dev/null; wait
kubectl exec $DBG -- iptables -t raw -D PREROUTING -s $FLOODER -j DROP
```

```
100000 packets captured
100662 packets received by filter
```

`-c 100000` stops it after 100,000 packets and `timeout 4` after four seconds; it reached the 100,000 well before the one-second flood ended. `tcpdump` takes its copy before the IPv4 layer, so it sees packets that `iptables` then drops. That's the first half of (c).

### The cluster's way: XDP

**XDP** (eXpress Data Path) is an eBPF program attached to one network interface. It runs once for each packet arriving there, before the IPv4 layer, and returns a verdict: `XDP_DROP` throws the packet away, and `XDP_PASS` hands it to the kernel as usual.

The program is the `code` list in `xdp.py`, thirteen instructions in the same eight-byte form as lesson 02's. It reads the packet as bytes at fixed positions, the header layouts from Act II: the Ethernet type at bytes 12 and 13, then the IPv4 source address at bytes 26 to 29 (14 bytes of Ethernet, then 12 into the IPv4 header). If the source is the flooder, it returns `XDP_DROP`; anything else passes. The rest is lesson 02's loader, with a program name and one addition: it **pins** the program, giving it a file name in the eBPF filesystem so that it outlives the Python process that loaded it.

Notice instructions 2 to 4, counting from 0 as the dump below does. They check that the packet is at least 34 bytes long before reading anything. `--no-bounds-check` loads the same program without them:

```bash
# [mac]
kubectl exec $DBG -- python3 /tmp/xdp.py $FLOODER --no-bounds-check || true
kubectl exec $DBG -- python3 /tmp/xdp.py $FLOODER /sys/fs/bpf/drop_flood
kubectl exec $DBG -- bpftool prog dump xlated pinned /sys/fs/bpf/drop_flood
```

```
REFUSED, errno 13
2: (69) r5 = *(u16 *)(r2 +12)
invalid access to packet, off=12 size=2, R2(id=0,off=12,r=0)
R2 offset is outside of the packet
processed 3 insns (limit 1000000) max_states_per_insn 0 total_states 0 peak_states 0 mark_read 0
command terminated with exit code 1
loaded and pinned at /sys/fs/bpf/drop_flood
   0: (79) r2 = *(u64 *)(r1 +0)
   1: (79) r3 = *(u64 *)(r1 +8)
   2: (bf) r4 = r2
   3: (07) r4 += 34
   4: (2d) if r4 > r3 goto pc+6
   5: (69) r5 = *(u16 *)(r2 +12)
   6: (55) if r5 != 0x8 goto pc+4
   7: (61) r5 = *(u32 *)(r2 +26)
   8: (56) if w5 != 0x50013ac goto pc+2
   9: (b7) r0 = 1
  10: (95) exit
  11: (b7) r0 = 2
  12: (95) exit
```

The verifier from lesson 02 refused it: reading byte 12 of a packet that might be shorter would read past its end. (Its `2:` is the Ethernet-type read, renumbered because three instructions were removed.) With the check, it loads. The dump shows the kernel's version. `r1` holds the program's *context* (lesson 02): for XDP, a small record whose first two 4-byte fields say where the packet starts and ends. The kernel's own record keeps those as 8-byte addresses, so the verifier rewrote instructions 0 and 1 into 8-byte reads (`u64`), at offsets 0 and 8. Two other things look odd and aren't. This CPU stores numbers lowest byte first, so the Ethernet type `08 00` reads as `0x8`, and the flooder's address `ac 13 00 05` (172.19.0.5) reads as `0x50013ac`. And `w5` is the lower 32 bits of `r5`, because an address is 32 bits.

Attach it to the node's interface. XDP has two modes, and native, the one in the driver, comes first:

```bash
# [mac]
kubectl exec $DBG -- ip link set dev eth0 xdpdrv pinned /sys/fs/bpf/drop_flood || true
kubectl exec $DBG -- ip link show eth0 | head -1
```

```
Error: veth: Peer MTU is too large to set XDP.
command terminated with exit code 2
11: eth0@if20: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 65535 qdisc noqueue state UP mode DEFAULT group default 
```

Refused. A kind node's interface is one end of a `veth` pair (Act IV 02), and the `veth` driver can run XDP natively only when the MTU of its other end fits in one page of memory, a few kilobytes. kind's Docker network uses a maximum transmission unit (MTU, Act II 03b) of 65,535 bytes. So use generic mode:

| Mode (`ip link` keyword) | Runs | skb built yet? | On kind |
|---|---|---|---|
| native (`xdpdrv`) | inside the driver | no | refused |
| generic (`xdpgeneric`) | just after the skb is built, before `tcpdump`, `tc` and `iptables` | yes | works | Turn on the kernel's per-program statistics first, which are off by default because counting costs a little:

```bash
# [mac]
kubectl exec $DBG -- sysctl -w kernel.bpf_stats_enabled=1
kubectl exec $DBG -- ip link set dev eth0 xdpgeneric pinned /sys/fs/bpf/drop_flood
kubectl exec $DBG -- bpftool net show dev eth0 | head -2
```

```
kernel.bpf_stats_enabled = 1
xdp:
eth0(11) generic id 4381
```

The same flood, the same measurement of `ip_rcv`:

```bash
# [mac]
kubectl exec $DBG -- bpftrace -q -e "$T" &
sleep 2; docker exec flooder python3 /flood.py $NODEIP 3; wait
kubectl exec $DBG -- bpftool prog show pinned /sys/fs/bpf/drop_flood | head -1
```

```
sent 1,610,000 packets in 3 s


@calls: 2650
@ns: 12360
4381: xdp  name drop_flood  tag b49190bca96a0553  gpl run_time_ns 27385452 run_cnt 1610040
```

`ip_rcv` ran 2,650 times in six seconds: the node's own traffic, on all its interfaces, each packet going all the way to a socket, which is why each took far longer. None of the flood reached the IPv4 layer. The program ran 1.6 million times, once per packet on `eth0`, for 27,385,452 nanoseconds in all: about 17 nanoseconds a packet. That is the program's own time, not the generic hook around it, so it isn't directly comparable with `ip_rcv`'s 147. It answers (b): yes, at XDP.

The flooder didn't send faster than it did under `raw`, though. (Send counts move between runs because sender and receiver share this laptop's CPUs.) On a `veth`, the sending side's kernel has already built the skb before XDP runs, so generic XDP saves only the receiver's IPv4 work. On a real network card, native mode runs before any skb exists, the saving XDP is known for, which this laptop can't measure.

### What you can no longer see

```bash
# [mac]
kubectl exec $DBG -- timeout 4 tcpdump -ni eth0 -c 100000 src $FLOODER 2>&1 | grep -E 'captured|received' &
sleep 1; docker exec flooder python3 /flood.py $NODEIP 1 >/dev/null; wait
kubectl exec $DBG -- sh -c "iptables-save | grep -c $FLOODER; true"
```

```
0 packets captured
0 packets received by filter
0
```

`tcpdump` saw nothing, and `iptables` has no rule that mentions the flooder. That's the second half of (c), and it's the price of XDP: a packet dropped there never reaches `tcpdump` or `iptables`. On a node where packets "vanish", check for a program on the interface before you blame the network:

| To see | Ask |
|---|---|
| is there an XDP program on this interface? | `bpftool net show`, as above |
| what does it do? | `bpftool prog dump xlated` |
| how often did it run, for how long? | `bpftool prog show`, with `kernel.bpf_stats_enabled=1` |
| how many did it *drop*? | only what the program itself counts |

A production XDP program counts its drops in a map; this one doesn't, so its drops can only be inferred.

### What this cannot settle

- **Packets leaving the node, or passing between Pods on it.** XDP sees only packets arriving on the interface it's attached to. Programs for the other directions attach at `tc`, which is where lesson 04 finds Cilium's.
- **Anything that needs state.** XDP runs before conntrack, so it can't say "replies to connections I started" (Act IV 03c). It decides on one packet's bytes.

### Tear it down

```bash
# [mac]
kubectl exec $DBG -- ip link set dev eth0 xdpgeneric off
kubectl exec $DBG -- sysctl -w kernel.bpf_stats_enabled=0
kubectl delete $DBG
docker rm -f flooder
docker exec $NODE ip link show eth0 | grep -c xdp || true
kubectl get all
cd .. && rm -rf before-iptables
```

```
kernel.bpf_stats_enabled = 0
flooder
0
No resources found in hops-verify namespace.
```

The pin lived in the debug container's own eBPF filesystem, so once the Pod is deleted nothing holds the program and the kernel frees it. The `0` is `grep -c xdp` on the node's interface: no XDP program left (`|| true` because `grep -c` exits with an error when it counts nothing). Only `service/kubernetes` should be left.

> **Check yourself**
>
> 1. Why did a drop in `INPUT` save only a quarter of the IPv4 layer's work per packet?
> 2. Where is the earliest place `iptables` can drop a packet, and what does it skip by dropping there?
> 3. Why did the verifier refuse the XDP program without instructions 2 to 4?
> 4. Why did native mode fail on a kind node, and what does generic mode give up?
> 5. Packets to a node are disappearing, and neither `tcpdump` nor `iptables -L` shows anything. Where do you look?

> **You understand this when you can** measure the cost of an `iptables` drop and say why its position changes it; read an XDP program as bytes at offsets and say why it needs its bounds check; and explain why an XDP drop is invisible to `tcpdump` and `iptables`, and how to find one.

**New words:** XDP · skb · native and generic mode · pinning

**Where you are now:** you can drop a flood before the kernel's IPv4 layer sees it, measure what that saves, and find a program that is dropping packets where the usual tools can't see.

**Which raises:** Cilium forwards every Pod's traffic with programs like this, attached to interfaces, and Act V 04b said its Services live in a map instead of `KUBE-SVC` chains. **On a cluster with no kube-proxy, where is a Service, and how do you read one?**

---

↑ **[Act XII overview](README.md)** · Prev: **[Reading it before it is encrypted](02b-reading-it-before-it-is-encrypted.md)** · Next: **[Cilium's datapath, opened](04-ciliums-datapath-opened.md)** →
