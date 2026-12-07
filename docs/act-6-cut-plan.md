# Act VI — the cut pass

Plan for shortening and simplifying Act VI (the control plane) without losing anything a later
lesson, drill or question relies on. **Status: approved 2026-11-29** — splits as below, drills merged and trimmed, lesson 09 keeps its
not-run banner (no VMs this pass).

## Why

The reader skipped Act VI and is reading it now. Every lesson but 02 and 03 is over the 2,000-word
prose budget, and every lesson is missing part of the lesson shape (wall, New words, Where you are
now, `# [mac]` tags). Many commands show no output, which breaks "every output quoted from a real
run" and pattern 3.

## How words are counted

`gen_figures.py` counts every word, code included. The budget (`PROSE_BUDGET = 2000`,
`tools/harness/invariants/lesson.py`) counts **prose only**. All numbers below are prose.

## The shape of the act after

| Lesson | Prose now | After | Change |
|---|---|---|---|
| 01 The API server is a filesystem | 2,548 | ~1,800 | cut in place |
| 02 Static pods | 1,297 | ~1,450 | add shape parts only |
| 02b What starts the kubelet | 3,152 | ~1,850 | cut in place |
| 03 The reconciliation loop | 1,663 | ~1,550 | tighten, add shape parts |
| 04 The cluster's own PKI | 2,334 | ~1,750 | cut in place |
| 05 etcd backup | 3,839 | ~1,300 | **split**: backup only |
| 05b Losing the store *(new)* | — | ~1,650 | from 05: lose it, restore, what you did not get back |
| 05c How many members *(new)* | — | ~1,000 | from 05: membership and quorum |
| 06 Upgrades and version skew | 3,669 | ~1,900 | cut; API-removal section moves out |
| 07 Node maintenance | 2,489 | ~1,700 | cut in place |
| 07b When an upgrade removes an API *(new)* | — | ~950 | from 06; after 07 because its example kind is the PodDisruptionBudget 07 introduces |
| 08 When the control plane breaks | 2,779 | ~1,900 | cut and reorder the three breaks |
| 09 Two machines from nothing | 2,427 | ~1,750 | cut in place (split into 09/09b optional) |
| **Total** | **26,197 in 10** | **~20,550 in 13** | about a fifth shorter, every lesson under budget |

## Applied to every lesson

- A **use-case wall** at the top: a situation at work, not "go and look".
- **New words** (at most five, never a concept introduced earlier: the harness fails it) and
  **Where you are now**, replacing "Which raises".
- `# [mac]` / `# [node: …]` on every shell block; `##` vs `###` headings made consistent.
- Undefined acronyms spelled out: PKI, CSR, RBAC, INI, SAN, CKA, WSL2, PDB.
- One idea per sentence; repeated restatements and rhetorical closers removed (pattern 5).
- **Missing outputs filled from real runs** on `netlab` (commands listed per lesson below). Output
  blocks are code, so they do not count against the budget.
- A single tear-down section ending with only `service/kubernetes` in `default`.
- Concepts added to `data/curriculum.json` (today it holds one Act VI concept, the PDB).

---

## Per lesson

### 01 — The API server is a filesystem (2,548 → ~1,800)

**Wall:** a colleague backs up the cluster with `kubectl get all -o yaml` (promoted from the Check
yourself).

| Section | Verdict |
|---|---|
| Why can't you find the Pod | ~180: keep what the node does hold, `get --raw`, the Act I quote |
| What is behind the paths | ~380: keep `etcd()` + its zsh reason, key rule, exceptions, key count, protobuf; cut the grep-filter paragraph |
| Can you watch a write happen | ~330: second watch uses `etcd watch`; halve the answer |
| What did that write pass through | ~550: **heading kept verbatim** (Act X 04 links to its anchor); all five requests and outputs kept |
| What does this cost you | merge into tear-down and Where you are now |

**Must keep:** `db-0`; `/registry/<kind>/<ns>/<name>` + `services/specs`, `minions`; `etcd()`
function (08, Act VII 09, Act X 06); three certs under `pki/etcd`, "mutual TLS" (05, 08); protobuf
(Act X 06); watch output (03, Act X 06); the six-stage pipeline (Act X 04:13,56,80).

**Runs needed:** a node-disk search for the object; `get pod -o yaml` excerpt; `get --raw | head`;
key count; both watches; final `get pods`. Add `minions` to the key filter (the text claims it is
in output that excludes it).

**Already wrong:** L46 "two lessons from now" → lesson 04; L310 "two objects" → one; the prose
"422"/figure "400" appear in no output.

### 02 — Static pods (1,297 → ~1,450)

**Wall:** you need to change an API-server flag and `kubectl delete` changes nothing (from the
Check yourself). No cuts.

**Must keep:** the four-file manifests `ls` (08, 09, drills); delete → it returns, crictl
`CREATED`/`ATTEMPT` unchanged (Q4, Act VII 01); `mv` out stops / back starts (08, drills); the
`etcd.yaml` volumes incl. `DirectoryOrCreate` (05); the Check yourself (Act X 03, README).

**Runs needed:** `get pods -l tier=control-plane`; delete + get; `crictl ps --name
kube-scheduler`; both `mv`s; `ls /var/lib/etcd/member/` (05:220 relies on it).

**Already wrong:** L88 "three times" lists two; L124 "next lesson's tools" → lesson 08; the ending
points at lesson 03's question, but the next lesson is 02b: pose 02b's two questions instead.
Define hostPath and "init system".

### 02b — What starts the kubelet (3,152 → ~1,850)

**Wall:** `systemctl restart` said OK and the node is still down (drill 13's real case).

| Section | Verdict |
|---|---|
| Intro | ~150: two questions + the (a)/(b)/(c) predict |
| The service is a file | ~170: cut `[Install]`, `WantedBy`, symlink, "target" |
| `ConditionPathExists` | ~300: every output verbatim |
| `Restart=always` | ~230: **keep `KillMode` and the 2/2 count** (sets up drill 9, cka-domain-map:42) |
| Drop-in + `daemon-reload` | ~400 merged: keep `DropInPaths`, `10-kubeadm.conf`, `ExecStart=` clears; cut `11-kind.conf`, WSL2, `EnvironmentFile=-` |
| `Slice=` | ~180: keep the cgroup-file match and the kubepods listing + `cgroupDriver`; cut path-separator paragraph |
| Journal | ~150: keep `-n` and the tmpfs location; cut binary-store paragraph |
| `systemctl status` | cut |

**Must keep:** systemd is PID 1 (Act XII 02); the Condition outputs (Q2b, drill 13); the three
journalctl flags (08:137); `daemon-reload` with the stderr warning (Q2c, drill 12, 09); slice
listing + `cgroupDriver` (09, Acts VII/XI/XII); tmpfs journal (cka-domain-map:42).

**Runs needed:** full `systemctl cat` (the lesson admits it trimmed it), `journalctl -n 3`, the
cleanup "back to two".

### 03 — The reconciliation loop (1,663 → ~1,550)

**Wall:** a dashboard says 3/3 while requests fail (not drill 2's wording). Move the three-loop
table to the top as the map. Collapse "status is a stored note", said four ways, to one.

**Add:** "`spec.nodeName` is written **once**". Act VII 01:68 and 04:419 credit Act VI with it and
no lesson says it.

**Must keep:** watch / compare / act (Act VII 09, 08b, Act X); `get replicaset` (Act VII 01:3);
READY 3/3 over two Pods + `readyReplicas` (Q5, drill 2); leader election ~20 s; `kubectl wait`
fooled; scheduler stopped → empty `nodeName`, `Events: <none>` (Act VII 01/02/04/09, drill 1, Q6).

**Runs needed:** it has 1 output for 11 commands; all of them. Optional: the leader Lease.

**Already wrong:** L46 "the last lesson" → lesson 02.

### 04 — The cluster's own PKI (2,334 → ~1,750)

**Wall:** a laptop holding a kubeconfig is stolen. What can the thief do, and how do you revoke it?

**Add:** a side-by-side table of the look-alikes: three CAs; `admin.conf` / `super-admin.conf` /
`kubelet.conf`; `apiserver-kubelet-client` vs `kubelet-client-current.pem`. Add the sentence "a
shell on a node is close to a shell in the cluster": five later places quote it as Act VI's, and it
is not here.

**Cut:** LibreSSL to one line; pre-2024 history; front-proxy from the loop; the kubeadm
re-introduction; CSR garbage collection.

**Must keep:** CN = user, O = group + the `kubeadm:cluster-admins` binding (05, drill 5, Acts
VIII/IX); nothing revokes (Act VIII 05, Q8); the `ls pki` map incl. `apiserver-etcd-client` (06,
Q13, Act X 09); `ca.key` mints anything (Acts VII/VIII/X); `super-admin.conf` / `system:masters`
(05, drill 5, Acts VIII/IX); the SAN on `apiserver.crt` (Act VII 10:47); CSR + `O=system:nodes`;
`check-expiration` with the API server down; `renew all` → restart → recopy `admin.conf`.

**Runs needed:** `config view`, `ca.crt` subject and dates, `stat`, the component loop, `get csr`,
`ls /var/lib/kubelet/pki/`, the real `check-expiration` table. **Verify** the Check yourself's "or
restart the kubelet": a kubelet restart probably does not reload static-Pod certificates.

### 05 → 05 / 05b / 05c (3,839 → ~3,950 over three)

05 holds three ideas: make a backup; lose the store and restore it; how many members etcd needs.

| New lesson | Takes | Notes |
|---|---|---|
| **05 etcd backup** | something worth losing; snapshot and verify; two binaries; read the Secret | Use lesson 01's `etcd()` (re-defined at the top) instead of typing the three-cert command twice. Simplify the grep to `grep -a -c hunter2`. |
| **05b Losing the store** | now lose it; getting it back; what you did not get back; the new-worker Check yourself | Opens with a setup block that repeats 05's namespace, Secret and snapshot (pattern 6). Add "a backup you have not restored is a hypothesis" (Act X 06:540 credits Act VI with it). |
| **05c How many members** | member list, ports 2379/2380, the majority table, learner, restore flags | Today has no by-hand part. Optional: three etcd containers, stop two, watch reads fail (needs a run). |

**Must keep:** snapshot path and TOTAL KEYS check (Act X 06); etcdctl vs etcdutl (Q10, 08);
`grep -a hunter2` + base64 count 0 (Act VII 05, Act X 06, 11); `Forbidden` + `auth whoami` +
super-admin after the loss (Q11, drill 5); Nodes gone, registers once, restart the kubelet not
`join` (drill 7); restore reverts beliefs not the world, `after-snap` orphan (Q12); majority table,
even sizes buy nothing (09:384, cka-domain-map:82).

**Runs needed:** nearly every command (snapshot save, `docker cp`, key count, `etcdctl version`,
`whoami`, `crictl ps`, `curl`, post-restore gets, the kubelet log line, the image tag's origin).

**Already wrong:** L258 `curl`s a Pod IP from the Mac, which L201 says cannot work →
`docker exec netlab-worker curl`; L3 "four lessons ago" → lesson 01; "Raft", "linearizable",
"learner" unexplained.

### 06 → 06 + 07b (3,669 → ~1,900 + ~950)

**Wall:** your version leaves support next month; upgrade without stopping traffic.

| Section | Verdict |
|---|---|
| Where a version is written + every component talks to one | merge, map first: a table of component / runs as / where its version lives |
| Skew policy | ~300: keep the table, why the kubelet gets 3, "a deadline" |
| Half an upgrade by hand | keep |
| The whole thing | ~400: keep the plan output, apply vs node, the six steps, the `dpkg -S` proof (moved up to where it is promised) |
| The other upgrade failure (API removal) | **move to 07b** |

**Must keep:** nothing newer than the API server (09, Q13); `kubectl` ±1 and why (Q14); kubelet
−3; four `image:` tags vs the kubelet package (Q15); `upgrade plan` output; "not for your lab —
read them, do not run them" **verbatim** (09:36 quotes it); the six-step sequence (07:3, 09); the
deprecated-API metric framed "before an upgrade" (Act XI 03, moves to 07b).

**Runs needed:** `/version`, `get nodes -o wide`, the `image:` grep, `kubelet --version`,
`kubectl version`, the `ImagePullBackOff` Pods, the full `dpkg` output.

**Already wrong:** the Check yourself answer says "two things are out of policy" then calls one
legal; L108 and test-yourself:212 say the components hold "no state" (etcd is one); L137 says
kube-proxy has "no node"; "resource version" collides with `metadata.resourceVersion`; L144
`apply v1.36.2` vs the plan's v1.37.0; L153 "the last lesson" → lesson 04.

### 07 — Node maintenance (2,489 → ~1,700)

**Wall:** a node needs a kernel patch tonight and its app must keep serving.

Replace the two-taints warning, said three times, with one 2-row table (taint, who sets it,
permanent?). Shorten the DaemonSet passage to a recall (Act V 01 introduced it; L103 wrongly says
it did not). Drop `preStop` (never defined, used nowhere). Spell out PodDisruptionBudget (PDB).

**Must keep:** cordon = `spec.unschedulable`, `patch` does the same, the stop-the-controller
experiment (Q16, Act VII 07:241); drain refuses DaemonSet Pods (Act VII 01, 07; 09); **a failing
drain cordons first** (Act VII 01:55, drill 8); `--dry-run=client` (Act X 04:437); drain = a
client-side eviction loop, Ctrl-C half-done (Q16, 09, drill 6); PDB message, 5-second retry, loud
vs silent, `--timeout`, voluntary only (drills 6/8, Q17).

**Runs needed:** most blocks, especially the **Pending** replacements (the key moment has no
output) and `get pdb` showing `ALLOWED DISRUPTIONS 0` (drills 6 and 8 read that column; the lesson
never shows it).

### 07b — When an upgrade removes an API (new, ~950)

The API-removal section from 06, with its outputs word for word. Wall: a chart fails to apply the
morning after an upgrade. By hand: the failing `policy/v1beta1` apply. Look: the `Warning:` header
and the `apiserver_requested_deprecated_apis` metric. Cluster's way: `api-resources` / `explain`.
Add a test-yourself question.

### 08 — When the control plane breaks (2,779 → ~1,900)

**Wall:** you edited the API-server manifest and kubectl died (Act X README:56's real case; moved up
from the Check yourself).

- Put the **two "five questions" methods** (Act V 08 vs Act VI 08) side by side in a 3-row table:
  axis, stopping rule, when to use.
- **Reorder the breaks** to match the depth: bad flag → missing image → bad YAML. Today L133 mentions
  the image's sandbox before the image break happens.
- Question 5 becomes a table (check, command, what it catches).
- The NotReady paragraph becomes one sentence pointing at drills 9–11.
- The Check yourself gets a new question (today it is test-yourself Q19 nearly verbatim).

**Must keep:** the five-question ladder and its "needs:" column (diagnose, Q18, Acts VII–X
diagnose pages, cka-domain-map); the opposite stopping rule; all three breaks and what each leaves
(drills 3/4, Q19, kubectl-speed); "evidence lives at the lowest layer that got far enough";
`logs --previous`; NOSPACE, `alarm list`, `endpoint status` (Q20, 05:362); the
`/tmp/apiserver.good` pattern (drills).

**Runs needed:** `/readyz`, events, `logs --previous`, `crictl ps -a` with Exited/ATTEMPT, the empty
crictl for YAML, the Ready sandbox for the image, Q5's checks; real journal lines in the figure.

**Already wrong:** the figure says the **middle** column ran a container (it is the right-hand
one); Q5 says "needs: nothing" but `etcd()` goes through `kubectl exec`; L286 "seven drills" → 13;
crictl is not "the tool the kubelet talks to" (it is another client of the same API). Define
"sandbox" (Act IV 06, unread).

### 09 — Two machines from nothing (2,427 → ~1,750)

**Wall:** Services answer from some Pods and not others on a hand-built cluster (the
`br_netfilter` symptom).

Drop multipass (pick lima, pattern 4); cut forward references to Acts VIII–X; mark Step 8's HA
`init` read-only; add a Check yourself.

**Must keep:** the filename; **the not-run banner** until it is run (cka-domain-map, the-exam-path,
Act X diagnose); every prerequisite earned from its failure; the cgroup-driver mismatch; init/join
and the two secrets; upgrade apply/node, drain/uncordon, `apt-mark hold`; `controlPlaneEndpoint`.

**Bugs:**
- The apt repo is pinned to `v1.34`, so `kubeadm=1.35.0-1.1` will not install without editing the
  sources list first.
- Step 2 greps `cgroupDriver` before `kubeadm init` writes the file.
- The flannel URL is unpinned (`master`).
- `kubectl run -it` breaks the no-pseudo-terminal rule.
- Prediction 4 cites drill 10, which the reader reaches after this lesson.

**Runs:** every output is "Expected". It needs two VMs, outside this pass unless you want it; the
banner stays.

---

## Supporting pages

### diagnose.md (9,042 words, 13 drills)

Seven drills repeat a lesson's own demo almost step for step: D1 (03), D2 (03), D3 + D4 (08), D6
(07), D7 (05b), D12 (02b), D13 (02b). Only D8–D11 teach something new, and they lean on things Act
VI never teaches:

| Drill | Assumes | Taught in |
|---|---|---|
| D5 | `kubectl auth can-i --list` | Act IX 06 |
| D8 | ResourceQuota, `maxUnavailable`, `--disable-eviction` | Act V kinds, Act VII 02, nowhere |
| D9 | `Unknown` vs `False`, EndpointSlice ready, `tolerationSeconds` | Act VII 03/04 |
| D10 | CNI config, kindnet | Act IV 06 (unread) |
| D11 | containerd-shim, the CRI socket | Act IV 05 (unread) |

**Recommendation:** merge D3 + D4 into one paired drill; fold D6 into D8's opening; shorten the rest
to the sizes the map gives (~5,000 words total). Keep drill numbers stable where they are linked
(Act VII 04 → drill 1, Act V 01 → drill 5, 09 → drill 10, exam-day.md:77). Give D5 and D8–D11 a
one-line "assumes" note naming where the missing idea is taught. Fix D9: its symptom and reveal
come from two different runs (different Pod names and IPs), and its curl IP is hard-coded.

### test-yourself.md (22 questions)

Each question maps to a lesson section. Re-point Q10–12 to 05/05b, Q13–15 stay with 06, and add one
for 07b and 05c. Q6, Q9 and Q19 duplicate a Check yourself: reword them when that Check yourself
changes. Q2c needs `memory.max`, which only drill 12 shows.

### README.md

Put a one-line-per-lesson map at the top. Fix the errors already there:

- "Drill 11 has no command" (it is drill 8)
- lesson 05 "delete a namespace" (it moves the whole store)

Update the counts: nine → thirteen lessons, twenty-two questions, thirteen drills.

---

## Downstream fixes (outside Act VI)

| File | Change |
|---|---|
| Act VII 01:68, 04:419 | fine once 03 says "written once" |
| Act VII 05:202, test-yourself:151; Act X 06:436,548; Act X 09:510 | fine once 04 has the "shell on a node" sentence |
| Act VII 07:241 | make "the taint stops the scheduler" vs 07's "the scheduler reads the field" one statement |
| Act VII 08c:35 | 01 only mentions CRDs in passing: re-point to Act V 06b / Act VII 09 |
| Act X 04:13 | anchor link: fine while 01's heading is kept verbatim |
| Act X 04:437 | `drain --dry-run=client` does read from the server: reword |
| Act X 06:415, 540 | "ended that lesson" → "Act VI's backup lesson"; the "hypothesis" line lands in 05b |
| 09:385, exam-prep/cka-domain-map.md:80–82 | point at 05b / 05c / 07b |
| exam-prep/cka-domain-map.md:43 | "eleven drills … verify-drill.sh" → thirteen, no script |
| exam-prep/the-exam-path.md:47 | lesson count |
| docs/lesson-index.md:94–104 | rewrite the Act VI entries ("7 drills" → 13) |
| docs/journey-map.md:23 | "8 lessons" |
| nav footers | 05 → 05b → 05c → 06; 07 → 07b → 08 |

---

## Order of work

The reader leads (CLAUDE.md). One lesson at a time, in reading order, starting where the reader is:

1. Cut and restructure the lesson from this plan.
2. Run every command that lacks output on `netlab` and paste it verbatim (clean up after).
3. Regenerate figures; harness `--strict`.
4. `lesson-reviewer` agent on the lesson; fix what it finds.
5. The reader rereads it. Then the next lesson.

After the last lesson: diagnose.md, test-yourself.md, README.md, the downstream table, curriculum
concepts, then the full regen chain and `--tighten-baseline`. Commit only when told.

## Progress

| Lesson | State |
|---|---|
| 01 | rebuilt 2026-11-29: 2,548 → 1,981 prose, every output re-run on netlab, reviewed, waiting for the reader's reread |
