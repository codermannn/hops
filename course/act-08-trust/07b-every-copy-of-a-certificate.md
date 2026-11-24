# Every copy of a certificate

On the Friday before the Saturday outage, the certificate monitor was green. It connected to checkout every minute and alerted if the certificate it saw was under 14 days from its end date. It never alerted, and the outage still happened.

Two things were wrong, and both are measurable. The monitor read the wrong certificate. And the chain had three places a stale copy could hide, of which the team had watched one.

> **Predict first —** a server is configured with a leaf and a chain file that still holds the **old** intermediate, on day 31. (a) What end date does a monitor that reads only the first certificate report? (b) What does a client that checks the whole chain say? (c) You fix the server's chain file and change nothing else. Does the same client now connect? (d) The client says `Verify return code: 10`. What does its **exit code** say?

### A server with the stale chain file

This uses the files from the last lesson. If you deleted them, rebuild them from that lesson's bench, since everything below depends on `root.crt`, `int1.crt`, `int2.crt`, `leaf.crt` and `leaf.key`.

`openssl s_server` is the TLS listener from lesson 06, `-www` makes it answer HTTP so the connection completes, and `-cert_chain` is the file of intermediates it sends after the leaf. Here it still holds the old one:

```bash
# [mac]
cd "${TMPDIR:-/tmp}/expiry"
D31=$(( $(date +%s) + 31*86400 ))
openssl s_server -cert leaf.crt -key leaf.key -cert_chain int1.crt -accept 4434 -www >s.log 2>&1 &
S=$!; sleep 2
echo "a monitor that reads the first certificate:"
echo | openssl s_client -connect localhost:4434 2>/dev/null | openssl x509 -noout -enddate
echo "a client that checks the chain, on day 31:"
echo | openssl s_client -connect localhost:4434 -CAfile root.crt -attime $D31 2>&1 \
  | grep -E '^ [0-9] s:|^   v:|Verify return'
kill $S
```

```
a monitor that reads the first certificate:
notAfter=Feb  2 00:54:21 2027 GMT
a client that checks the chain, on day 31:
 0 s:CN=checkout.example.test
   v:NotBefore: Nov  4 00:54:21 2026 GMT; NotAfter: Feb  2 00:54:21 2027 GMT
 1 s:CN=Toy Issuing CA
   v:NotBefore: Nov  4 00:54:21 2026 GMT; NotAfter: Dec  4 00:54:21 2026 GMT
Verify return code: 10 (certificate has expired)
```

That answers (a) and (b). One connection, two verdicts. `openssl x509` on what `s_client` printed read the first certificate and reported a date 59 days out, while the same connection fails verification because of the second. **A monitor that reads the leaf can be green through the whole outage.**

Now fix only the chain file, on the same port and with the same client and clock:

```bash
# [mac]
openssl s_server -cert leaf.crt -key leaf.key -cert_chain int2.crt -accept 4434 -www >s.log 2>&1 &
S=$!; sleep 2
echo | openssl s_client -connect localhost:4434 -CAfile root.crt -attime $D31 2>&1 \
  | grep -E '^ [0-9] s:|^   v:|Verify return'
kill $S
```

```
 0 s:CN=checkout.example.test
   v:NotBefore: Nov  4 00:54:21 2026 GMT; NotAfter: Feb  2 00:54:21 2027 GMT
 1 s:CN=Toy Issuing CA
   v:NotBefore: Nov  4 00:54:30 2026 GMT; NotAfter: Nov  4 00:54:30 2027 GMT
Verify return code: 0 (ok)
```

Answer (c): yes. The only difference is which intermediate the server sends. And together with the last lesson, it names the two places an old copy hides:

| Where | What it holds | Who writes it |
|---|---|---|
| The sender's chain file | the intermediates it sends | whoever deployed the server |
| The client's trust bundle | the certificates it treats as anchors | whoever built the client |

The first can be fixed by the team that owns the server. The second belongs to every team that calls it, and a renewal job that does not know those files exist cannot touch them.

### A client that says yes to a dead chain

Question (d). Run the client against the stale server again and look at the exit code. `-verify_return_error` makes the client stop the handshake when verification fails; without it the client only reports the problem. Compare:

```bash
# [mac]
openssl s_server -cert leaf.crt -key leaf.key -cert_chain int1.crt -accept 4434 -www >s.log 2>&1 &
S=$!; sleep 2
echo | openssl s_client -connect localhost:4434 -CAfile root.crt -attime $D31 >/dev/null 2>&1; echo "plain: $?"
echo | openssl s_client -connect localhost:4434 -CAfile root.crt -attime $D31 -verify_return_error >/dev/null 2>&1; echo "strict: $?"
kill $S
```

```
plain: 0
strict: 1
```

**The plain client exits `0` on a chain it just called expired.** It prints `Verify return code: 10`, finishes the handshake and succeeds, because opening a connection and approving a certificate are separate decisions to it. A script, health check or library that does not insist on the second carries on with a chain it knows is dead. It is the same trap as lesson 06's client certificate, in a different place: the success you see is not the verdict you wanted.

### Look ahead, in every copy

`openssl x509 -checkend N` asks whether a certificate will still be valid in N seconds. It prints the answer and exits `0` or `1`. Ask 45 days ahead, which is more than the intermediate's 30, so it shows up:

```bash
# [mac]
for f in leaf int1 int2 root; do printf '%-5s' $f; openssl x509 -in $f.crt -noout -checkend $((45*86400)); done
```

```
leaf Certificate will not expire
int1 Certificate will expire
int2 Certificate will not expire
root Certificate will not expire
```

That is one certificate per file. A real trust bundle or chain file holds **many certificates in one file**, and `openssl x509` reads only the first. See it on a bundle of three, then split it and check each:

```bash
# [mac]
cat root.crt int1.crt int2.crt > bundle.pem
openssl x509 -in bundle.pem -noout -subject
mkdir -p split && awk '/BEGIN CERT/{n++} {print > ("split/c" n ".pem")}' bundle.pem
for f in split/c*.pem; do printf '%s  ' "$f"; openssl x509 -in "$f" -noout -subject -checkend $((45*86400)) | tr '\n' ' '; echo; done
```

```
subject=CN=Toy Root
split/c1.pem  subject=CN=Toy Root Certificate will not expire 
split/c2.pem  subject=CN=Toy Issuing CA Certificate will expire 
split/c3.pem  subject=CN=Toy Issuing CA Certificate will not expire 
```

The first command saw one certificate of three and would have reported the root, 10 years from expiry. The loop found the old intermediate in the middle. So the useful artefact is not a script but a **list**: every chain file a server sends, every trust bundle a client loads, each with a named owner, and the check above run over all of them. A renewal that leaves one off is the next Saturday.

### Clean up

```bash
# [mac]
cd "${TMPDIR:-/tmp}" && rm -rf expiry
```

> **Check yourself —** a script checks the end date of the first certificate in a bundle file that holds the root, the old intermediate and the new one. It reports 10 years. What is wrong with that, and what would you change?

<details>
<summary>Answer</summary>

`openssl x509` reads only the first certificate in a file, which here is the root. The old intermediate, the one that is about to expire, is never looked at. Split the bundle into one certificate per file and run `-checkend` over each, alerting on the shortest.

</details>

> **You understand this when you can** show one connection that a leaf-only monitor calls healthy and a verifying client rejects; name the two places a stale intermediate can live and who owns each; say what `-verify_return_error` changes about a client's exit code; and check every certificate in a bundle rather than the first.

**New words:** none

**Not in this lesson:** automating the renewal of any of these files, and revocation, which lesson 05 covered.

**Where you are now** — Act VIII has taken you from "did this change?" to a chain that can be verified, rotated and looked after. Every check in it ends at a **name**, though, and a name is not a permission.

**Which raises:** the act is finished and the lock is open. Look at what you can now do, though, and notice how narrow it is. You can prove that a connection reaches the party named in a certificate, and you can read a name out of `depth=0` — `CN=rahul`, `O=kubeadm:cluster-admins`. **And then what?** A name is not a permission. Nothing in this act has any opinion about what `rahul` may do, and that group string means anything at all only because something *outside* the certificate treats it as meaningful. Act VI has already shown you that a cluster does this in more than one way — one group is granted its power by a rule you can read and edit, and another is hardwired into the API server and consults no rule whatsoever. Cryptography cannot tell those two apart. It put a string in a field, correctly, and stopped.

Which is the handover. Cryptography answers *who is this*, and the question it does not touch — **what may they do** — is a different subject with its own vocabulary, its own models, and its own catastrophic failure modes. That is **[Act IX](../act-09-identity/README.md)**, and it starts by making you prove that the distinction is real rather than taking it on trust. Carry one habit into it: every time you meet a rule granting a permission, ask this act's question in its new costume — *what is being proved here, and what is merely being assumed?*

---

↑ **[Act VIII overview](README.md)** · Prev: **[The certificate that expired on a Saturday](07-the-certificate-that-expired-on-a-saturday.md)** · Next: **[Test yourself](test-yourself.md)** →
