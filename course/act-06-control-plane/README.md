# Act VI — The cluster that runs itself

Act V left you able to debug a cluster's whole network path from first principles, and carefully never mentioned who was arranging any of it. kube-proxy "watches the API server." The kubelet "writes `/etc/resolv.conf`." A CNI plugin is "invoked when a Pod is scheduled." Scheduled by whom? Watched from where? Every lesson in that act leaned on a machine it declined to open.

This act opens it — and the surprise is how little is in there.

There is no orchestrator. No component in Kubernetes calls another component. There is one document store, a set of processes that each watch it for one specific discrepancy and act on that discrepancy alone, and a convention that they coordinate by editing fields on shared objects rather than by talking. That is the entire architecture. Once you have seen it, most Kubernetes failures stop being mysterious and become a question of *which loop is not running*, which is a question with a short list of answers.

You already have the shape of it. In Act I, `/proc` turned out to be a filesystem interface answered by running code rather than by fetching bytes. Here the same trick is played across a fleet: a tree of paths, a fixed set of verbs, and processes behind them. Act I's resolution — that *"everything is a file" is a claim about the interface, not a claim that bytes exist anywhere* — is the thing this act cashes in.

## The lab for this act

The same `kind` cluster as Act V. If you have it, you are ready; if not, [the Act V lab lesson](../act-05-kubernetes/01-lab-with-kind.md) builds it in a minute.

One difference in character, though, and it is worth naming before you start. Act V's experiments read files. **This act's experiments stop things** — you will move a control-plane manifest out of its directory and watch a cluster lose an ability. Every such move has a matching restore in the text, but the responsibility is yours: if you stop reading mid-lesson, you leave a cluster with a component missing. The check is always the same one command, and it is worth making a habit of it before you close the terminal:

```bash
docker exec netlab-control-plane ls /etc/kubernetes/manifests/     # all four, every time
```

A cluster missing its scheduler looks completely healthy until the moment something needs placing.

## The lessons — read in this order

- **01 · [The API server is a filesystem](01-the-api-server-is-a-filesystem.md)** — go looking for a Pod on the node's disk, fail, find the tree it actually lives in, and then read the six stages a write walks to get there off the four different errors they refuse with.
- **02 · [Static pods — where the control plane lives](02-static-pods.md)** — the API server is a Pod, so who starts it? The boot-order paradox, and the directory that breaks it.
- **02b · [What starts the kubelet](02b-what-starts-the-kubelet.md)** — the one component that is not a Pod is a systemd unit, and every `restart`, `stop`, `daemon-reload` and `journalctl -u` this act uses is in that file. Read it, and find that `systemctl show` is a formatted read of Act IV's cgroup files.
- **03 · [The reconciliation loop](03-the-reconciliation-loop.md)** — stop a controller and watch a Deployment stop defending itself. Three loops, no calls between them.
- **04 · [The cluster's own PKI](04-the-clusters-own-pki.md)** — you have been authenticating with a file this whole time. Read what it claims about you, and find out what nothing can revoke.
- **05 · [Losing the cluster, and getting it back](05-etcd-backup-and-restore.md)** — snapshot the store, delete a namespace for real, and put it back. Then work out what a restore does *not* undo.
- **06 · [Upgrades, and what is allowed to be out of step](06-upgrades-and-version-skew.md)** — derive the skew rules from the fact that no component calls another, and find where a version is actually written down.
- **07 · [Taking a node out of service](07-node-maintenance.md)** — cordon is one field; drain is a loop in your terminal. Then meet the one request the cluster is allowed to refuse.
- **08 · [When the control plane breaks](08-when-the-control-plane-breaks.md)** — Act V's five questions, pointed down the dependency stack instead of the network stack. Break the API server on purpose and find out where the evidence went.

Then, once the nine above are done, one appendix that needs machines rather than containers:

- **09 · [Two machines, from nothing](09-two-machines-from-nothing.md)** — `kind` did about a dozen things to those nodes before the first Pod ever ran, and never said what. Build a cluster by hand on two VMs, earning each prerequisite from the failure that happens without it, then run the in-place upgrade this lab cannot host. **It is also the one page in the course its author has not run**, and it says so at the top.

Then, when you have worked through all nine lessons and the appendix:

- **[Test yourself](test-yourself.md)** — twenty-two questions, answers folded away. Attempt each before opening it.
- **[Diagnose it](diagnose.md)** — thirteen on-call drills that put your cluster into a genuinely broken state and hand you only the symptom, Drills 9–11 and 13 are one symptom — a `NotReady` node — with four different causes, separated by two fields and one command; drill 13 is the one where nothing crashed and the log is empty because nothing ran. Drill 11 has no command at the end of it: the node is shared, the blocker belongs to a tenant you do not own, and every fix that works is somebody else's decision.
- **[The instrument panel](../../reference/index.md)** — where to look a tool or a `/proc` path up once you have stopped meeting it for the first time. [The map](../../reference/where-it-lives.md) ties every tool to the piece of kernel state it reads; [the grammar](../../reference/under-the-hood/grammar.md) is the naming convention that makes an unfamiliar command guessable.

> **On verification.** All nine numbered lessons have been run against a real cluster (`kind`, Kubernetes v1.36.1, etcd 3.6.8 — lesson 02b on v1.37.0) and corrected against what actually happened — including several places where the cluster contradicted the text outright. The drills in `diagnose.md` reuse those verified commands but have not been walked end to end as drills, so treat their timings as the least-tested thing here. The appendix (lesson 09) is the exception and carries its own banner: it needs two VMs and a hypervisor, which the authoring environment did not have, so its outputs are expected rather than measured.

## What breaks here

Two failure modes, and they are opposites.

The first is the one Act V's Gateway API lesson planted: **an object the cluster stores but nobody reconciles.** A Deployment that wants three replicas and has two. A Pod that is `Pending` with no node. In both cases the record is perfect and the loop is absent, and no amount of staring at the YAML will show you that — because the YAML is right. The instinct this act builds is to ask *which process should have acted on this, and is it running?* before asking what is wrong with the manifest.

The second is the mirror image: **an object nobody is reconciling from.** A static Pod you delete comes straight back, and not because a loop rescued it — because the loop that owns it is reading a file on a node and has never cared what the API says. There the authority is elsewhere, and the mistake is editing the wrong copy.

Underneath both sits the sharpest problem of all: the tool you would normally reach for to investigate a broken control plane is `kubectl`, which talks to the control plane. When the API server is what is down, your whole Act V toolkit goes quiet at once. Everything in this act that works by reading files on a node — `kubeadm certs check-expiration`, the manifest directory, the kubelet's own config — works precisely because it needs no cluster. The diagnostic lesson that finishes this act goes further down still, to the container runtime and the kubelet's logs.

> **The question to carry forward:** if no component calls another, what is left to break — and what does the wreckage look like when the thing that broke is the thing you would use to look?
