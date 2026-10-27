# Why Kubernetes exists — the jobs you did by hand

At the end of Act IV you could run a container with nothing but the kernel: you made its network namespace, plugged in a veth, gave it an address and a route, wrote a NAT rule so others could reach it, and started the program inside. Every step was yours.

That works for one app on one machine, on a quiet afternoon. This lesson asks what it would take to keep doing it **for real**: many apps, several machines, all day, with things breaking. You will do it once more by hand, break it twice, and write down every job you had to do. Then you'll hold that list up against what Kubernetes is made of.

There is no cluster in this lesson. It runs in the netshoot container you used in Acts II to IV.

### One app, by hand, one more time

Start the lab. This time leave off `--network host`: everything happens inside this one container, which has its own network namespace to play in. Commands marked `# [mac]` run in your Mac's terminal, and `# [lab]` ones inside this netshoot container.

```bash
# [mac]
docker run --rm -it --privileged --name lab nicolaka/netshoot
```

Inside it, build one "app": a namespace with a veth, an address and a route, and a tiny web server.

```bash
# [lab]
ip netns add app1                                          # a private network for the app
ip link add veth-app1 type veth peer name eth0 netns app1  # a cable: one end here, one end inside
ip addr add 10.0.1.1/24 dev veth-app1
ip link set veth-app1 up
ip -n app1 addr add 10.0.1.2/24 dev eth0                   # the app's address
ip -n app1 link set eth0 up
ip -n app1 route add default via 10.0.1.1                  # the app's way out

printf 'HTTP/1.0 200 OK\r\n\r\nhello from app1\n' > /tmp/reply
ip netns exec app1 socat TCP-LISTEN:8080,fork,reuseaddr SYSTEM:'cat /tmp/reply' 2>/dev/null &
```

`ip -n app1 …` is shorthand for `ip netns exec app1 ip …`: run this `ip` command inside `app1`. The `printf` line writes a tiny HTTP response into a file, which the next line serves.

### What `socat` is doing

`socat` ("socket cat") connects two things and copies bytes between them, the way `cat` copies a file to your screen. Here the two things are a listening TCP socket and a command:

| Part of the command | What it does |
|---|---|
| `TCP-LISTEN:8080` | Make a TCP socket, bind it to port 8080, and wait for callers. That is Act I's `socket()`, `bind()`, `listen()`, `accept()` |
| `reuseaddr` | Set `SO_REUSEADDR`, so restarting `socat` doesn't fail while old connections finish closing (Act I) |
| `fork` | For each caller, make a child process to handle it, so the parent goes back to waiting for the next one |
| `SYSTEM:'cat /tmp/reply'` | In that child, run `cat /tmp/reply`, and copy whatever it prints to the caller |
| `2>/dev/null &` | Throw away `socat`'s log lines (it prints a harmless note each time `curl` hangs up), and run it in the background |

So it is a three-line web server: wait for a connection, then send it a file. That's the same job Act I's `minihttp` did, with the HTTP response written in advance.

<details>
<summary>See it yourself: the system calls, with <code>strace</code></summary>

Act I watched `minihttp` with `strace`. Do the same to `socat` on a spare port, in a second shell (`docker exec -it lab bash` from your Mac):

```bash
# [lab] — second shell
strace -f -e trace=socket,socketpair,setsockopt,bind,listen,accept,dup3,execve \
  socat TCP-LISTEN:9090,fork,reuseaddr SYSTEM:'cat /tmp/reply'
```

From the first shell, call it once with `curl -s http://127.0.0.1:9090/`. The second shell shows (trimmed):

```
socket(AF_INET, SOCK_STREAM, IPPROTO_TCP) = 5
setsockopt(5, SOL_SOCKET, SO_REUSEADDR, [1], 4) = 0
bind(5, {sa_family=AF_INET, sin_port=htons(9090), sin_addr=inet_addr("0.0.0.0")}, 16) = 0
listen(5, 5)                      = 0
accept(5, {… sin_addr=inet_addr("127.0.0.1")}, …) = 6
socketpair(AF_UNIX, SOCK_STREAM, 0, [5, 7]) = 0
dup3(7, 0, 0)                     = 0
dup3(7, 1, 0)                     = 1
execve("/bin/sh", ["sh", "-c", "cat /tmp/reply"], …)
execve("/bin/cat", ["cat", "/tmp/reply"], …) = 0
```

Read it top to bottom:

1. `socket`, `bind`, `listen`: a listening socket on `0.0.0.0:9090`, exactly like `minihttp`.
2. `accept` hands back a new descriptor, `6`, for this one caller.
3. `socketpair` makes a private two-ended channel (`5` and `7`). `dup3(7, 0)` and `dup3(7, 1)` make one end the command's standard input and output (Act I's fd table).
4. `sh` runs `cat`, which writes the file to its output, into the channel.
5. `socat` copies whatever comes out of the channel's other end into connection `6`. That copying is the "cat" in "socket cat".

Ctrl-C to stop it.

</details>

`socat` is your "app". Check it answers:

```bash
# [lab]
curl -s http://10.0.1.2:8080/
```

```
hello from app1
```

Now give it a **front door**: one fixed address that clients use, which you point at wherever the app is. It is the `DNAT` rule from Act IV 03a. The address `10.99.0.1` belongs to nothing. The rule just rewrites it.

```bash
# [lab]
iptables -t nat -A OUTPUT -d 10.99.0.1 -p tcp --dport 80 -j DNAT --to-destination 10.0.1.2:8080
curl -s http://10.99.0.1/
```

```
hello from app1
```

Count what you just did: a namespace, a cable, two addresses, a route, a program started, a NAT rule. That is nine commands for one copy of one app.

### Break it: the app crashes

Programs crash. Simulate it:

> **Predict first —** you kill `socat`. Then you `curl` the front door. Do you get a quick error or a long wait? And who starts the app again?

`pkill socat` stops every process named `socat`.

```bash
# [lab]
pkill socat
curl -sS -m3 http://10.99.0.1/
```

```
curl: (7) Failed to connect to 10.99.0.1:80 after 0 ms: Could not connect to server
```

A quick error. The namespace is still there with its address, so its kernel answers "nobody is listening on 8080". And nothing starts the app again. **It stays dead until you notice and restart it.** At 3am, that is you, woken by a phone.

Notice something about that namespace. Act IV 01 said a namespace exists only while something is in it, yet `app1` is now empty and still there:

```bash
# [lab]
ip netns pids app1          # every process inside app1
ls -la /var/run/netns/
```

```

-r--r--r--    1 root     root             0 Oct 21 04:31 app1
```

No processes, but a file. `ip netns add` left `/var/run/netns/app1` behind, and that file **pins** the namespace: while the file exists, the namespace stays, even with nobody inside. (Act IV 02 called this a bind mount.) Remember the pin. It comes back in lesson 02.

### Break it again: the app comes back somewhere else

Restart it, but this time it gets a new address, as it would if it were rebuilt on another machine:

```bash
# [lab]
ip netns exec app1 socat TCP-LISTEN:8080,fork,reuseaddr SYSTEM:'cat /tmp/reply' 2>/dev/null &
ip -n app1 addr flush dev eth0
ip -n app1 addr add 10.0.1.3/24 dev eth0
ip -n app1 route add default via 10.0.1.1
```

Two things worth knowing about that snippet:

- **You could reuse `10.0.1.2` here.** Nothing in Linux stops you. We pick a new address because in Kubernetes *you don't get to choose*: a replacement Pod gets whatever address the network plugin has free, often on a different machine. The `10.0.1.3` line imitates that.
- **`socat` starts before the address changes, and still works.** `TCP-LISTEN:8080` listens on *every* address in the namespace, not on `10.0.1.2` in particular. The listener doesn't care which address `eth0` has. The only thing that goes stale is whoever remembered the old address.

> **Predict first —** the app is running again, at `10.0.1.3`. Does the front door `10.99.0.1` work?

```bash
# [lab]
curl -sS -m3 http://10.99.0.1/
```

```
curl: (28) Connection timed out after 3004 milliseconds
```

It doesn't, and this time you get a slow, silent failure instead of a quick error. The app is fine. The front door still sends everyone to `10.0.1.2`, where nothing lives now. Fix it by hand:

```bash
# [lab]
iptables -t nat -R OUTPUT 1 -d 10.99.0.1 -p tcp --dport 80 -j DNAT --to-destination 10.0.1.3:8080
curl -s http://10.99.0.1/
```

```
hello from app1
```

It works again, because you noticed the address changed and rewrote the rule.

Tear it down. Exiting the container is enough, because `--rm` throws everything away:

```bash
# [lab]
exit
```

### Why not just write a script?

The obvious answer to nine commands is a shell script. Put the nine lines in `start-app.sh` and run it.

But look at what broke. Both failures happened **after** the steps had all run successfully. A script runs its steps once and exits. It cannot notice that the app died ten minutes later, or that its address changed. What you needed was not a faster way to run the steps. It was **something that keeps checking**, that keeps comparing "what should be running" with "what is running" and fixes the difference, forever.

Hold on to that idea. It is the heart of how Kubernetes works, and it gets its proper name later in this act.

### Now scale it up

Picture the real version: 50 apps, 3 copies of each, on 3 machines. Machines get rebooted. Apps crash. New versions roll out every day.

Here are the jobs you just did by hand, plus the ones that only appear when there is more than one machine:

| # | The job | You did it with |
|---|---|---|
| 1 | Build each app's network: namespace, cable, address, route | `ip netns`, `ip link`, `ip addr`, `ip route` |
| 2 | Start the program inside it | `ip netns exec … socat` (what `docker run` does for you) |
| 3 | Notice when it dies, and start it again | you, at 3am |
| 4 | Keep a front door pointing at wherever the app is *now* | rewriting the `DNAT` rule |
| 5 | Give the front door a name, so nobody needs to know the address | — (Act II: `/etc/hosts`) |
| 6 | Decide which machine each copy runs on | — (there was one machine) |
| 7 | Keep 3 copies alive, and replace any that vanish | — (there was one copy) |
| 8 | Write down what you want, so all of the above agree | — (it was in your head) |

> **Predict first —** some of these jobs have to happen **on every machine**, because they touch that machine's own namespaces and rules. Others only need doing **once for the whole group**. Sort the eight into those two piles before you read on.

<details>
<summary>The two piles</summary>

**On every machine:** 1, 2, 3 and 4. Building a namespace, starting a program, watching it and writing NAT rules all happen in *that* machine's kernel. Nobody can do them from somewhere else.

**Once for the whole group:** 5, 6, 7 and 8. Deciding placement, counting copies, remembering what you asked for and keeping one shared set of names are about all the machines together.

Job 5 is a little different from the rest. A name server is just another app: it runs somewhere in the group, and the apps on every machine ask it. There is still only one set of names.

</details>

### Each job is a program

Kubernetes is **one program per job on that list**. That is all it is. Here are their names. You don't need to remember them yet: each one gets its own lesson, and this table is kept in [the Act V overview](README.md) to look up.

| # | The job | The Kubernetes program | Runs |
|---|---|---|---|
| 1 | Build each app's network | a **CNI plugin** | every machine |
| 2 | Start the program | a **container runtime** | every machine |
| 3 | Notice it died, restart it | the **kubelet** | every machine |
| 4 | Keep the front door pointing at the app | **kube-proxy** | every machine |
| 5 | Names for front doors | **CoreDNS** | as an app, somewhere |
| 6 | Pick a machine | the **scheduler** | once |
| 7 | Keep N copies | the **controllers** | once |
| 8 | Write down what you want | the **API server** | once |

Four words name the shape of the whole thing:

- A **cluster** is the group of machines, run as one.
- A **node** is one machine in it. Jobs 1–4 run on every node.
- The **control plane** is jobs 6–8: the programs that decide, once, for the whole cluster.
- A **Pod** is Kubernetes's name for one "app1": a namespace with its cable and address, and the program or programs inside it.

And you talk to all of it with **kubectl**, a command-line tool that sends your requests to the API server.

### The map

This is the whole cluster on one page. Each lesson in this act starts with the slice of it that the lesson is about, so you always know where you are.

```mermaid
flowchart TB
  YOU["you: kubectl"]
  subgraph CP["control plane: once for the cluster"]
    API["API server<br/>job 8: what you asked for"]
    SCH["scheduler<br/>job 6: which node"]
    CTL["controllers<br/>job 7: keep N copies"]
  end
  subgraph N1["node: every machine"]
    KL["kubelet<br/>job 3: start, watch, restart"]
    RT["container runtime<br/>job 2: start programs"]
    CNI["CNI plugin<br/>job 1: namespace, cable, address"]
    KP["kube-proxy<br/>job 4: front-door NAT rules"]
    POD["Pods the scheduler<br/>placed on this node"]
  end
  DNS["CoreDNS<br/>job 5: names<br/>just an app: a few Pods,<br/>on whichever nodes they land"]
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

Read it with your list in hand. Job 5 sits outside the node box on purpose: CoreDNS isn't on every machine. It runs as a couple of ordinary Pods, placed like your own apps. **You** only ever talk to the API server, and only to write down what you want. Everything else watches the API server and does its one job. The kubelet sees "a Pod should run on my node" and asks the runtime to start it. The runtime asks the CNI plugin to build its network, which is your nine commands, done by a program. kube-proxy sees "this front door should lead to these Pods" and rewrites the NAT rules, which is your fix after the second break, done every time.

This is not a new idea. Google ran its whole fleet this way for a decade with a system called Borg, and described it in a 2015 paper. Kubernetes is the open-source rebuild of that idea, started in 2014 by some of the same engineers.

> **Check yourself —** in the second break, the app was healthy but the front door sent everyone to its old address. Which program on the map prevents that, and what does it need to know to do it?

<details>
<summary>Answer</summary>

**kube-proxy**, job 4. To keep the front door right it needs the app's *current* addresses, and it gets them by watching the API server, which hears about every new Pod and every address. When an address changes, kube-proxy rewrites the `DNAT` rule, exactly as you did with `iptables -R`, but within a second or two and on every node.

</details>

> **You understand this when you can** build one app's network and front door by hand, break it the two ways this lesson did, and explain why a script can't fix either. Name the eight jobs, sort them into "every node" and "once per cluster", and put each Kubernetes program's name against its job on the map.

**New words:** cluster · node · control plane · Pod · kubectl. The program names in the table are introduced properly in the lessons that use them.

**Where you are now** — You know what Kubernetes is *for*, and what it's made of: one program per job you used to do by hand. What you don't have yet is a real one. Where do you get several Linux machines to run it on, on a laptop?

---

← Prev: **[Act IV — How a layer is made](../act-04-one-pretends-many/07-how-a-layer-is-made.md)** · ↑ **[Act V overview](README.md)** · Next: **[A cluster on your laptop](01-lab-with-kind.md)** →
