# CNI — the veth-pair installer

The last lesson found every Pod's network namespace pinned at `/var/run/netns/cni-…`, with `pause` living in it. But a fresh namespace has nothing in it except `lo` (Act IV 01). The Pod you looked at had an `eth0` with an address, and routes out. Somebody plugged in that cable, picked that address and wrote those routes, every time a Pod was born, without you. In [lesson 00](00-why-kubernetes.md) that was job 1, and you did it by hand. This lesson finds the program that does it now, and has you run it yourself.

```mermaid
flowchart LR
  KL["kubelet"] --> RT["containerd"]
  RT --> CNI["CNI plugin"]
  CNI --> POD["Pod: eth0, address, routes"]
  classDef here stroke-width:3px;
  class CNI here;
```

*This lesson: the program that wires each Pod.*

### What the plugin has to build

Make one Pod to look at, as in the last lesson:

```bash
# [mac]
kubectl create deployment web --image=nginx
kubectl rollout status deployment web
kubectl get pods -o wide
```

```
NAME                   READY   STATUS    RESTARTS   AGE   IP            NODE
web-7887448d46-4b7cq   1/1     Running   0          2s    10.244.1.60   netlab-worker
```

Open a shell on that node in a second terminal and keep it. Find the Pod's namespace the way you did in lesson 02, and save its name:

```bash
# [mac] — second terminal
docker exec -it netlab-worker bash
```

```bash
# [node]
crictl pods --name web --state ready                   # note the POD ID
crictl inspectp <POD-ID> | grep -m1 /netns/            # the pinned file
NS=cni-c6892e42-69ba-3a48-b76d-b4591824c2ee            # yours, from the line above
```

Now look at the wiring from both ends: inside the Pod's namespace, and in the node's own.

```bash
# [node]
ip netns exec $NS ip -4 -o addr show eth0     # inside: the Pod's address
ip netns exec $NS ip route                    # inside: the Pod's routes
ip route | grep 10.244.1.60                   # outside: the node's route to it (your Pod IP)
```

```
11: eth0    inet 10.244.1.60/24 brd 10.244.1.255 scope global eth0

default via 10.244.1.1 dev eth0
10.244.1.0/24 via 10.244.1.1 dev eth0 src 10.244.1.60
10.244.1.1 dev eth0 scope link src 10.244.1.60

10.244.1.60 dev vethf5cde8dc scope host
```

That's a veth pair, the cable from Act IV 02. One end is `eth0` inside the Pod. The other end, `vethf5cde8dc`, is in the node. Inside, everything goes to `10.244.1.1`. Outside, the node has one route saying "`10.244.1.60` is down this cable". Five things were built:

1. a veth pair, with one end moved into the namespace and renamed `eth0`
2. an address for `eth0`, `10.244.1.60`, that no other Pod has
3. the Pod's routes, all pointing at `10.244.1.1`
4. an address on the node's end of the cable (the next lesson looks at it)
5. the node's route back to the Pod

One thing in the Pod's routes may surprise you. Act IV 02 showed that `ip addr add 10.244.1.60/24` adds a route `10.244.1.0/24 dev eth0` by itself, meaning "the whole `/24` is right here on this cable". Here that route says `via 10.244.1.1` instead. The plugin replaced it, so that even neighbours in the same `/24` are reached through the node. The third route, `10.244.1.1 dev eth0 scope link`, says the gateway itself is directly on the cable. The next lesson shows why the plugin wants this. On the node's side, `scope host` on a route just means "this route is for delivering to something on this machine".

> **Predict first —** how many of those five could you build yourself with the Act IV commands you already know?

All five. Lesson 00 did the same with `ip link add … type veth`, `ip addr add` and `ip route add`. The hard part is not the commands. It's item 2: picking an address that is free, and remembering it is taken, for every Pod, forever. So rather than type the commands again, let's run the program that kind uses, by hand.

### The plugin is a program in a folder

You saw this folder in [lesson 01](01-lab-with-kind.md):

```bash
# [node]
ls /opt/cni/bin
cat /etc/cni/net.d/10-kindnet.conflist
```

```
host-local  loopback  portmap  ptp
```

```
{
	"cniVersion": "0.3.1",
	"name": "kindnet",
	"plugins": [
	{
		"type": "ptp",
		"ipMasq": false,
		"ipam": {
			"type": "host-local",
			"dataDir": "/run/cni-ipam-state",
			"routes": [ { "dst": "0.0.0.0/0" } ],
			"ranges": [ [ { "subnet": "10.244.1.0/24" } ] ]
		},
		"mtu": 65535
	},
	{
		"type": "portmap",
		"capabilities": { "portMappings": true }
	}
	]
}
```

(The real file has some blank lines, trimmed here.) Each `"type"` names a program in `/opt/cni/bin`:

| Program | Its job |
|---|---|
| `ptp` | **p**oint-**t**o-**p**oint: make a veth pair, one end in the Pod and one in the node, with a route at each end (items 1, 3, 4, 5) |
| `host-local` | hand out an address from `10.244.1.0/24` and write down that it's taken (item 2). This job is called **IPAM**, IP address management |
| `portmap` | not used yet. For a Pod that asks for a port on its node (`hostPort`), it writes a DNAT from that node port to the Pod. Lesson 06's front-door proxy is one |

Three small settings in the config, so they don't worry you:

- `"mtu": 65535`: the size of the largest packet on the veth. That matches the node's own `eth0` on kind (`ip link show eth0` says `mtu 65535`), so nothing is lost at the Act IV 04 size trap.
- `"ipMasq": false`: don't add NAT for traffic leaving the Pod. kindnet does that itself, in a `KIND-MASQ-AGENT` chain, only for traffic leaving the cluster.
- `loopback` (in the folder, not in this file): containerd runs it on every Pod to bring up `lo`.

`10.244.1.0/24` is this node's slice of Pod addresses. The control-plane node's config says `10.244.0.0/24`. [Lesson 03b](03b-pod-to-pod.md) shows who hands out the slices.

These programs follow a standard called **CNI**, the Container Network Interface. CNI is not a program. It's an agreement on how to call one: put the config on the program's input, set a few environment variables, and it does the wiring and prints what it built. The variables are the whole interface:

| Variable | Means |
|---|---|
| `CNI_COMMAND` | `ADD` to wire a namespace, `DEL` to unwire it |
| `CNI_NETNS` | which namespace: the pinned file |
| `CNI_IFNAME` | what to call the interface inside (`eth0`) |
| `CNI_CONTAINERID` | any ID, so the plugin can find its notes again at `DEL` |
| `CNI_PATH` | where to find other plugins (`ptp` runs `host-local` itself) |

### Run it yourself

Make an empty namespace, as containerd would:

```bash
# [node]
ip netns add byhand
ip netns exec byhand ip link show eth0
```

```
Device "eth0" does not exist.
```

Now the config. The `.conflist` lists two plugins to run in order. You'll run only the first, so copy out its part, plus the `cniVersion` and `name` at the top:

```bash
# [node]
cat > /tmp/ptp.json <<'EOF'
{
  "cniVersion": "0.3.1",
  "name": "kindnet",
  "type": "ptp",
  "ipMasq": false,
  "mtu": 65535,
  "ipam": {
    "type": "host-local",
    "dataDir": "/run/cni-ipam-state",
    "routes": [ { "dst": "0.0.0.0/0" } ],
    "ranges": [ [ { "subnet": "10.244.1.0/24" } ] ]
  }
}
EOF
```

> **Predict first —** `web` got `10.244.1.60`. What address will your namespace get?

Call the plugin. The variables go in front of the command, which sets them for that one command only, and `<` feeds it the file:

```bash
# [node]
CNI_COMMAND=ADD CNI_NETNS=/var/run/netns/byhand CNI_IFNAME=eth0 \
CNI_CONTAINERID=byhand CNI_PATH=/opt/cni/bin \
/opt/cni/bin/ptp < /tmp/ptp.json
```

```
{
    "cniVersion": "0.3.1",
    "interfaces": [
        { "name": "vethf148845e", "mac": "fa:58:42:95:1d:dc" },
        { "name": "eth0", "mac": "36:b3:ee:08:16:80", "sandbox": "/var/run/netns/byhand" }
    ],
    "ips": [
        { "version": "4", "interface": 1, "address": "10.244.1.61/24", "gateway": "10.244.1.1" }
    ],
    "routes": [ { "dst": "0.0.0.0/0" } ],
    "dns": {}
}
```

(Shown compacted. Yours prints one field per line.) It made a veth pair, put `eth0` in `byhand`, and gave it `10.244.1.61`, the next free address. Look at both ends, exactly as you did for `web`:

```bash
# [node]
ip netns exec byhand ip -4 -o addr show eth0
ip netns exec byhand ip route
ip route | grep 10.244.1.61
```

```
11: eth0    inet 10.244.1.61/24 brd 10.244.1.255 scope global eth0

default via 10.244.1.1 dev eth0
10.244.1.0/24 via 10.244.1.1 dev eth0 src 10.244.1.61
10.244.1.1 dev eth0 scope link src 10.244.1.61

10.244.1.61 dev vethf148845e scope host
```

The same shape as `web`, line for line. And it works: reach the `web` Pod from your namespace (use your `web` IP):

```bash
# [node]
ip netns exec byhand curl -s -o /dev/null -w '%{http_code}\n' http://10.244.1.60
```

```
200
```

A namespace you made, wired by the plugin, talking to a real Pod. No Kubernetes was involved. Now see how `host-local` remembered the address:

```bash
# [node]
ls /run/cni-ipam-state/kindnet/
cat /run/cni-ipam-state/kindnet/10.244.1.61; echo
cat /run/cni-ipam-state/kindnet/10.244.1.60; echo      # web's
```

```
10.244.1.3  10.244.1.4  10.244.1.60  10.244.1.61  last_reserved_ip.0  lock

byhand
eth0

08e5209919e334a1d26330d2eb728121136aabe44375e02687490f7c91bf6f71
eth0
```

**One file per address in use**, named after the address. Inside is the `CNI_CONTAINERID` it was given and the interface name. For yours, that's the `byhand` you typed. For `web`, it's the Pod's POD ID. Check:

```bash
# [node]
crictl pods --name web -q
```

```
08e5209919e334a1d26330d2eb728121136aabe44375e02687490f7c91bf6f71
```

The same long ID. `.3` and `.4` are the two CoreDNS Pods. `last_reserved_ip.0` holds the last address handed out, and the next one goes just after it. That's why addresses on this node keep climbing (`.60`, `.61`) instead of reusing small numbers.

So now the words have a meaning you've seen:

- **CNI** is the agreement: config on the input, five variables, JSON out.
- A **CNI plugin** is a program that follows it, like `ptp` and `host-local`.
- **"Install a CNI"** means putting those programs in `/opt/cni/bin` and a config file in `/etc/cni/net.d`, on every node. On kind, the programs come with the node image and the `kindnet` Pod on each node writes the config (it mounts `/etc/cni/net.d` from the node). On a real cluster, the plugin's own Pod (Calico's, for example) usually copies both into place.

### Who runs it for a real Pod?

You played the caller. For a real Pod, the caller is **containerd**. Ask it where it looks:

```bash
# [node]
crictl info | grep -A2 '"binDirs"'
crictl info | grep '"confDir"'
```

```
      "binDirs": [
        "/opt/cni/bin"
      ],
      "confDir": "/etc/cni/net.d",
```

So for every Pod, in order:

1. The kubelet sees a Pod assigned to its node (lesson 01b) and asks containerd for it. Their shared language is called the **CRI**, the Container Runtime Interface; `crictl` speaks it too.
2. containerd makes the namespace and pins it at `/var/run/netns/cni-…` (lesson 02), and starts `pause`.
3. containerd reads the config in `/etc/cni/net.d` and runs `/opt/cni/bin/ptp` with `CNI_COMMAND=ADD`, as you just did.
4. Only then does it start your containers inside.

containerd keeps a note of every call it made, and the note names the Pod:

```bash
# [node]
grep -ho 'K8S_POD_NAME","[^"]*"' /var/lib/cni/results/kindnet-*
```

```
K8S_POD_NAME","web-7887448d46-4b7cq"
K8S_POD_NAME","coredns-bc9d49fb7-tc7ss"
K8S_POD_NAME","coredns-bc9d49fb7-wcqpr"
```

One per Pod with its own network on this node. Each file also holds the namespace path and the result JSON the plugin printed, so containerd can run `DEL` with the same details when the Pod goes. Do that for yours:

```bash
# [node]
CNI_COMMAND=DEL CNI_NETNS=/var/run/netns/byhand CNI_IFNAME=eth0 \
CNI_CONTAINERID=byhand CNI_PATH=/opt/cni/bin \
/opt/cni/bin/ptp < /tmp/ptp.json
ip netns exec byhand ip link show eth0
ls /run/cni-ipam-state/kindnet/
```

```
Device "eth0" does not exist.
10.244.1.3  10.244.1.4  10.244.1.60  last_reserved_ip.0  lock
```

`DEL` prints nothing when it works. The cable is gone, and so is the `10.244.1.61` file, so that address can be given out again. Remove the namespace and the config too:

```bash
# [node]
ip netns delete byhand
rm /tmp/ptp.json
```

### Where all of this is kept

### Where all of this is kept

| What | Where | Who writes it |
|---|---|---|
| The veths, addresses and routes | kernel memory, read with `ip` (and `/sys/class/net/<veth>/`) | the plugin, at `ADD` |
| Which addresses are taken | `/run/cni-ipam-state/kindnet/<ip>` | `host-local` |
| What was done for each Pod | `/var/lib/cni/results/` | containerd |
| How to wire a Pod on this node | `/etc/cni/net.d/10-kindnet.conflist` | the `kindnet` Pod |
| The plugin programs | `/opt/cni/bin/` | the node image |

**Clean up:**

```bash
# [mac]
kubectl delete deployment web
```

Type `exit` in the node shell.

> **Check yourself —** someone deletes `/opt/cni/bin/ptp` on the worker. What happens to Pods already running there? And to the next new Pod?

<details>
<summary>Answer</summary>

The running Pods keep working. Their veths, addresses and routes are in the kernel, and the plugin only runs at `ADD` and `DEL`, so nothing needs it while they run. The next new Pod gets stuck at `ContainerCreating`: containerd makes and pins the namespace, then can't find `ptp` to wire it, so the Pod never starts. `kubectl describe pod` shows why, in its events: `FailedCreatePodSandBox … plugin type="ptp" failed (add): failed to find plugin "ptp" in path [/opt/cni/bin]`. Put the file back and, within a few seconds, the kubelet tries again and the Pod starts.

</details>

> **You understand this when you can** run `/opt/cni/bin/ptp` by hand with `ADD` and `DEL` and name the five things it builds, find the IPAM file for any Pod's address, and say who calls the plugin for a real Pod.

**New words:** CNI · CNI plugin · IPAM · CRI

**Not in this act:** writing your own plugin, and giving one Pod several networks (Multus). The CNI specification lives at [cni.dev](https://www.cni.dev/docs/spec/).

**Where you are now** — You can wire a namespace by hand and say who does it for a real Pod. But one of the five things the plugin built looks wrong: every Pod's cable ends at `10.244.1.1`, the same address on every cable. Is that allowed? Does the prefix length matter? And is there a bridge behind the cables, as in Act IV?

---

← Prev: **[The Pod — one network namespace, shared](02-pod-networking.md)** · ↑ **[Act V overview](README.md)** · Next: **[The node's end of the cable](03a-the-nodes-end-of-the-cable.md)** →
