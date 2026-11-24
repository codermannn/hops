# The certificate that expired on a Saturday

At ten past two on a Saturday morning, the certificate of the **intermediate CA** reached its end date. That is the middle link of the company's chain: a certificate signed by the root, which in turn signs the certificates services actually use, so that the root key can stay offline.

The platform team had planned for it. A renewal job ran, a new intermediate was in place by quarter past two, and every service certificate was reissued on schedule. All the graphs stayed green.

Checkout failed anyway, for six hours, and for one reason. The payments service called its card processor through a client that had a file of "certificates I trust", and that file held the **old intermediate**. Nobody had touched the file, because nothing in the renewal process knew it existed.

[Lesson 05](05-certificates.md) showed you a leaf certificate expiring. It never asked what happens when a link in the **middle** of the chain expires, and who is left holding a copy.

> **Predict first —** you will build a root that lasts ten years, an intermediate that lasts 30 days, and a leaf that lasts 90 days. Commit to an answer for each. (a) On day 31 the leaf still has two months left. Does it verify? (b) You replace the intermediate with a new certificate over the **same key**. Must every leaf be reissued? (c) You replace it with one over a **new key**. Now? (d) One client holds only a copy of the **old** intermediate. After the replacement, does it connect?

### The bench

Three certificates in a chain, built with lesson 05's commands. The one new idea is that the dates are chosen so the middle one dies first.

```bash
# [mac]
mkdir -p "${TMPDIR:-/tmp}/expiry" && cd "${TMPDIR:-/tmp}/expiry"
openssl genpkey -algorithm ED25519 -out root.key
openssl req -new -x509 -key root.key -out root.crt -days 3650 \
  -subj "/CN=Toy Root" -addext "basicConstraints=critical,CA:TRUE"
openssl genpkey -algorithm ED25519 -out int.key
openssl req -new -key int.key -out int.csr -subj "/CN=Toy Issuing CA"
printf 'basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign\n' > ca.ext
openssl x509 -req -in int.csr -CA root.crt -CAkey root.key -out int1.crt \
  -days 30 -extfile ca.ext 2>/dev/null
```

`CA:TRUE` is lesson 05's second rule, the flag that lets a certificate sign others. `pathlen:0` says this CA may sign leaves but not further CAs, and `keyCertSign` says its key may be used for signing certificates and nothing else. The `2>/dev/null` hides the progress lines `openssl x509 -req` prints (`subject=…`).

Now the leaf, signed by the intermediate and valid for three times as long:

```bash
# [mac]
openssl genpkey -algorithm ED25519 -out leaf.key
openssl req -new -key leaf.key -out leaf.csr -subj "/CN=checkout.example.test"
printf 'subjectAltName=DNS:checkout.example.test\nbasicConstraints=CA:FALSE\n' > leaf.ext
openssl x509 -req -in leaf.csr -CA int1.crt -CAkey int.key -out leaf.crt \
  -days 90 -extfile leaf.ext 2>/dev/null
for f in root int1 leaf; do printf '%-5s' $f; openssl x509 -in $f.crt -noout -subject -enddate | tr '\n' ' '; echo; done
```

```
root  subject=CN=Toy Root notAfter=Nov  1 00:54:21 2036 GMT
int1  subject=CN=Toy Issuing CA notAfter=Dec  4 00:54:21 2026 GMT
leaf  subject=CN=checkout.example.test notAfter=Feb  2 00:54:21 2027 GMT
```

`openssl` signed a 90-day leaf under a 30-day parent without a word. It does not check that a child fits inside its parent, so that mistake is yours to make.

Now verify it, then ask again on a day after the middle one dies. `-attime` makes the verifier pretend it is a given moment (seconds since 1970), so you can test a Saturday without waiting for it. `-untrusted` marks `int1.crt` as a certificate the sender handed over: it may be used to build the chain, but is not trusted on its own.

```bash
# [mac]
openssl verify -CAfile root.crt -untrusted int1.crt leaf.crt
D31=$(( $(date +%s) + 31*86400 ))   # day 31: one day after the 30-day intermediate ends
openssl verify -attime $D31 -CAfile root.crt -untrusted int1.crt leaf.crt; echo "exit $?"
```

```
leaf.crt: OK
CN=Toy Issuing CA
error 10 at 1 depth lookup: certificate has expired
error leaf.crt: verification failed
exit 2
```

### Every link has its own clock

Read the error, not the exit code. `at 1 depth` means the **second** certificate in the chain (depth 0 is the leaf), and it is the intermediate that is out of date. The leaf has 59 days left and that does not matter.

That answers (a). **A chain's lifetime is the shortest lifetime among its links, whatever the leaf says about itself.**

### Replace it, keeping the key

Replacing a certificate with a new one before the old one runs out is **certificate rotation**. For a CA there are two ways to do it, and they are different questions, which are predictions (b) and (c). First, ask the root for a new certificate over the **same** public key, with the same name and a year of life:

```bash
# [mac]
D31=$(( $(date +%s) + 31*86400 ))
openssl x509 -req -in int.csr -CA root.crt -CAkey root.key -out int2.crt \
  -days 365 -extfile ca.ext 2>/dev/null
openssl verify -attime $D31 -CAfile root.crt -untrusted int2.crt leaf.crt
```

```
leaf.crt: OK
```

The leaf was **not** touched, and it verifies. A signature is made by a key, not by a certificate. The new intermediate is a different certificate over the same key, so everything that key signed still verifies against it. **Rotating a CA over its own key is invisible to everything it has already issued.**

### The client that kept the old one

Prediction (d). Payments held a copy of the old intermediate as its **trust bundle**: the file of certificates a client treats as its anchors. Lesson 05's `-CAfile root.crt` was a trust bundle with one entry. A client can also trust an intermediate directly, and `-partial_chain` lets a chain stop there, which is what payments did.

```bash
# [mac]
D31=$(( $(date +%s) + 31*86400 ))
echo "today, trusts only the OLD intermediate:"
openssl verify -partial_chain -CAfile int1.crt leaf.crt
echo "day 31, same file:"
openssl verify -partial_chain -attime $D31 -CAfile int1.crt leaf.crt
echo "day 31, the renewed file:"
openssl verify -partial_chain -attime $D31 -CAfile int2.crt leaf.crt
```

```
today, trusts only the OLD intermediate:
leaf.crt: OK
day 31, same file:
CN=Toy Issuing CA
error 10 at 1 depth lookup: certificate has expired
error leaf.crt: verification failed
day 31, the renewed file:
leaf.crt: OK
```

Same error as before, but **nothing on the server side can fix it**. The expired certificate is not in the chain the server sends. It sits in the client's own file, so reissuing every leaf in the company changes nothing. That is the Saturday: the renewal job renewed everything it owned, and the stale copy lived somewhere it did not.

### Replace it with a new key

Now the other kind of rotation, a fresh key under the same name:

```bash
# [mac]
D31=$(( $(date +%s) + 31*86400 ))
openssl genpkey -algorithm ED25519 -out int3.key
openssl req -new -key int3.key -out int3.csr -subj "/CN=Toy Issuing CA"
openssl x509 -req -in int3.csr -CA root.crt -CAkey root.key -out int3.crt \
  -days 365 -extfile ca.ext 2>/dev/null
openssl verify -attime $D31 -CAfile root.crt -untrusted int3.crt leaf.crt 2>&1 | head -3
openssl x509 -in leaf.crt -noout -ext authorityKeyIdentifier
```

```
CN=checkout.example.test
error 7 at 0 depth lookup: certificate signature failure
error leaf.crt: verification failed
No extensions in certificate
```

The failure moved to depth 0, the **leaf**, with a different error. The last line explains how. These certificates carry no key identifier, so the verifier can only find a leaf's issuer **by name**. It found `CN=Toy Issuing CA`, tried that certificate's key against the leaf's signature, and the arithmetic said no. **A name finds the candidate; only the key confirms it.**

So a new key is a bigger change than new dates: every leaf must be reissued, and you should know which of the two you are doing before the Saturday arrives.

<!-- figure -->

```
   day 0                                   day 30 31            day 90
   root         |===================================================>  (10 years)
   intermediate |=====================X                                (30 days)
   leaf         |==================================X.....              (90 days)
                                      ^
                  verify at day 31: error 10 at depth 1. the leaf's
                  remaining 59 days are never reached.

   same key, new dates  -> every leaf still verifies
   new key, same name   -> error 7 at depth 0, reissue every leaf
   client holds old one -> only the client's file can fix it
```

> **Check yourself —** a monitor alerts when the **leaf's** `notAfter` is under 14 days away. On day 31, using the dates above, is it silent or alerting? And is checkout up?

<details>
<summary>Answer</summary>

It is silent: the leaf's `notAfter` is Feb 2, 59 days away, which is more than 14. And checkout is down for every client that verifies the chain, because the intermediate expired a day earlier. The monitor watches the wrong clock. It should check every certificate in the chain and alert on the shortest.

</details>

> **You understand this when you can** say why a chain lives only as long as its shortest link and read `error 10 at 1 depth` as "the second certificate"; rotate an intermediate over the same key and predict that leaves stay valid; say what a new key breaks and why the error appears at depth 0; and explain why a client's own trust bundle cannot be fixed from the server.

**New words:** intermediate CA · certificate rotation · trust bundle

**Not in this lesson:** automating rotation, and where else copies hide. That is the next lesson.

**Where you are now** — You know a chain has a clock on every link, and that a stale copy of a link can sit in a client's own file. You found it only because you knew where to look. How would you have found it on Friday, before it failed, in every place a copy can live?

**Which raises:** the monitor in *Check yourself* was green all Friday. What would a monitor that is **not** green have to read, and why does a plain `openssl` client say `0` when the chain is dead?

---

↑ **[Act VIII overview](README.md)** · Prev: **[The lock, opened](06-tls-opened.md)** · Next: **[Every copy of a certificate](07b-every-copy-of-a-certificate.md)** →
