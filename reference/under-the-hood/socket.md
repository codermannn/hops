# `socket` — an ordinary connection, like your application makes

**What you see in `strace`:** `socket(AF_INET, SOCK_STREAM｜SOCK_DGRAM, …)` then `connect()`

Eleven tools, and their shared property is the one that makes them trustworthy: **they reach the
network the same way your application does.** No raw packets, no privileged channel. If one of these
works and your service does not, the difference is in your service. If one of these fails, so will your
service.

[`nc`](../tools/nc.md) · `socat` ·
[`curl`](../tools/curl.md) · [`dig`](../tools/dig.md) ·
`drill` · `host` ·
`nslookup` · `getent hosts` ·
[`iperf3`](../tools/iperf3.md) · [`ping`](../tools/ping.md) ·
[`openssl`](../tools/openssl.md)

---

## The name-resolution split that causes the most confusion

Four of these resolve names, and **they do not resolve them the same way.** This is the single most
valuable distinction on the page, because it is the difference between "DNS is fine" and "the
application still cannot connect".

| Tool | Path it takes | So it tells you |
|---|---|---|
| [`dig`](../tools/dig.md), `drill` | straight to a nameserver over UDP/TCP, **skipping NSS entirely** | what DNS says |
| `getent hosts` | glibc's Name Service Switch: `/etc/nsswitch.conf`, then `/etc/hosts`, then DNS | **what your application will actually get** |
| `host`, `nslookup` | a resolver library, but not the full NSS chain | roughly what DNS says |

Measured: `getent hosts localhost` opened **no socket at all** — `/etc/hosts` answered and NSS stopped
there. That is why *"`dig` works but the app can't resolve it"* is a real and common state, and why
`getent` is the tool that diagnoses it.

## `ping` is not a raw-socket tool any more

Measured in the lab image, `ping -c1 127.0.0.1` opens `AF_INET, SOCK_DGRAM` — **not `SOCK_RAW`**. These
are ICMP datagram sockets, gated by `net.ipv4.ping_group_range`, and they are the reason `ping` no
longer ships setuid. Its relatives `arping` and
[`traceroute`](../tools/traceroute.md) *are* still [`packet`](packet.md) tools, so `ping`
working while they fail is a permissions story, not a network one.

## What these tools are active about

Unlike [`procfs`](procfs.md) or [`netlink`](netlink.md), every tool here **sends traffic**. That is
their whole method: they produce the evidence rather than reading state that already exists. Two
consequences worth holding:

- They perturb what they measure. An `iperf3` run fills the link you are diagnosing.
- They appear in the other side's logs. A `curl` is a request; an `nc -z` is a connection attempt.

---

## What `socket` can never tell you

**Why it failed.** A socket tool gives you the verdict — connected, refused, timed out, resolved — and
almost never the cause. `Connection refused` means something sent a RST; it does not tell you whether
that was a firewall, a missing listener, or a NAT rule sending you somewhere unexpected.

For the cause you have to leave this interface: [`netlink`](netlink.md) for the rule or route that did
it, [`packet`](packet.md) to see whether the bytes left at all, [`probe`](../how-tools-work.md) for which kernel
function dropped them.

## What streams here

**Nothing.** There is no streaming form of an ordinary socket tool — each run is one exchange. `curl`
in a loop is polling, and a `watch nc -z` will miss a service that flapped between checks.

---

Next: [`packet`](packet.md), for when you need to see the bytes rather than the verdict.
