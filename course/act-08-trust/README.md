# Act VIII — Trust on an untrusted wire

Five acts ago you were handed a lock and told, in as many words, not to look inside it:

> *"Notice what you just did: you used the lock, read its label, and trusted it — but you never looked inside. What is a 'cipher suite' actually doing? How does `TLS_AES_256_GCM_SHA384` turn a wire that any router can read into a secret only two endpoints share, when they've never met and the whole handshake crossed the network in the clear? How can a signature prove a stranger's identity?"*

That was [the TLS lesson](../act-03-the-internet/05-tls.md), and it named the hole it was leaving. This is the act that fills it.

You have not been idle in the meantime, and it has not been wasted. You have driven TLS, terminated it at an Ingress, read a certificate chain with `openssl s_client`, found a private key sitting in a Secret, and watched a cluster mint certificates for its own components. Every one of those was a *use* of something you could not yet explain. **The question this act answers is not "what is cryptography" but "what exactly was I trusting?"**

## Preface — The mathematics behind hash security

How can a 256-bit hash offer only 128 bits of protection against collisions? A hash gives a file a fixed-length fingerprint. A collision happens when two different files get the same fingerprint. These twelve optional experiments build up to the answer using only arithmetic. You can also [start with hashing](01-hashing.md) and come back when you reach the birthday paradox.

Start with three light switches. Each can be on or off independently. How many settings can you make with one switch, then two, then three? Why?

Open one experiment at a time. Make a prediction, run the block in Python 3, then explain the result aloud before moving on. Change a number and try again if you're unsure. Each block runs on its own.

<details>
<summary>01 · Counting — can you list every setting exactly once?</summary>

Draw two branches from each setting, one for each position of the new switch. Use 0 for off and 1 for on.

```python
rows = [""]
for switch in "ABC":
    rows = [row + state for row in rows for state in "01"]
    print(switch, *rows)
```

Each of the four two-switch settings gives two rows, one ending in 0 and one in 1. That's four groups of two, or eight. If C had three positions instead, how many rows would you draw?

</details>

<details>
<summary>02 · Powers — what happens when you double the number of switches?</summary>

A bit is one switch. Predict the counts for four and eight bits. Flip a digit below and see what changes.

```python
bits = "00000101"
print("value", int(bits, 2))
for n in (3, 4, 8):
    print(n, "bits give", 2**n, "settings")
```

Write **N** for the number of settings and **n** for the bit count. Multiplying 2 by itself n times gives **N = 2^n**. Python writes powers with `**`. Each of 16 left halves can sit beside any of 16 right halves. That's 16 × 16 = 256 outputs for our tiny hash. Why does adding one bit double the count while doubling the bits squares it?

</details>

<details>
<summary>03 · Logarithms — how many bits can label a million boxes?</summary>

Start at one box. Count doublings until there are enough labels.

```python
boxes = 1_000_000
n = 0
while 2**n < boxes:
    n += 1
    print(n, 2**n)
```

The base-two logarithm, **log₂ N**, asks which power of two gives N. For 256 the answer is exactly 8. A million falls between the counts for 19 and 20 bits, so round up to 20 whole bits. How many bits would 257 outputs need?

</details>

For the remaining experiments imagine an ideal hash. Each **new, distinct input** lands independently in one of N equally likely boxes. Repeating an input always gives the same output. We'll simulate fresh inputs by drawing numbers with replacement.

<details>
<summary>04 · Probability — will box 42 get exactly one hit in 256 draws?</summary>

```python
from random import randrange
for trial in range(10):
    draws = [randrange(256) for _ in range(256)]
    print("42:", "*" * draws.count(42), "occupied:", len(set(draws)))
```

One of 256 boxes is your target. That gives each draw a 1/256 chance. The stars count actual hits. Why can one run have empty boxes and another have several hits on 42?

</details>

<details>
<summary>05 · Independence — after ten misses, is a hit due?</summary>

Try a coin first, then a die. Imagine the last ten results all missed zero.

```python
from random import randrange
for sides in (2, 6):
    history = [1] * 10
    print(history, "next draw:", randrange(sides))
```

The draw uses only the number of sides. No outcome was removed. A fresh hash still has a 1/256 chance of hitting 42. What would change if you drew numbered cards and kept each card out?

</details>

<details>
<summary>06 · Complements — what is the chance of at least one hit?</summary>

With two boxes and two draws, list 00, 01, 10, 11. If 0 wins, how many sequences lose both times?

```python
for N, k in [(2, 2), (256, 1), (256, 256)]:
    miss = 1 - 1/N
    print(N, k, 1 - miss**k)
```

Only 11 loses twice. Each draw keeps half the remaining losing paths. In general a miss has probability 1 − 1/N. Multiply that fraction for **k** independent attempts, then subtract from 1 to include every way to win. **P(hit at least once) = 1 − (1 − 1/N)^k**, where P means probability. Why do 256 attempts leave about 37% of searches unsuccessful?

</details>

<details>
<summary>07 · Expectation — is the average wait also the halfway point?</summary>

Predict which comes first. Watch how many searches finish in each group of 64 attempts.

```python
from random import randrange
waits = []
for trial in range(2000):
    k = 1
    while randrange(256) != 42:
        k += 1
    waits.append(k)
for start in range(0, 512, 64):
    print(start+1, "-" , start+64, "*" * (sum(start < w <= start+64 for w in waits)//10))
print("mean", sum(waits)/len(waits), "over 512", sum(w > 512 for w in waits))
for goal in (0.5, 0.99):
    k = 0
    while 1 - (255/256)**k < goal:
        k += 1
    print(goal, k)
```

Call the average wait E. Spend one attempt. On a miss you're back at the start, so E = 1 + (255/256) × E. Subtract the repeated part and E/256 = 1, giving E = 256. Long waits pull the mean above the 50% point of 178 attempts. Even 1,177 attempts only just cross 99%. Why can no finite number guarantee a hit?

</details>

<details>
<summary>08 · Pairs — how many comparisons does a fifth person add?</summary>

Draw A, B, C and D. Connect every pair once. Predict the new lines for E and F.

```python
people = ""
for new in "ABCDEF":
    print(new, [old + new for old in people])
    people += new
```

Four people give six lines. E adds four and F adds five. With k people each has k − 1 partners. Counting from both ends counts AB and BA twice, so the number of unique pairs is **k(k − 1)/2**. How many pairs can ten distinct hash inputs produce?

</details>

<details>
<summary>09 · Birthdays — do 23 people give an even chance of a match?</summary>

Assume 365 equally likely days and independent birthdays. Try 22 and 23 people, then switch to 256 days for our hash.

```python
from random import randrange
N, k = 365, 23
clear = 1
seen = set()
for i in range(k):
    day = randrange(N)
    print(i+1, day, "repeat" if day in seen else "")
    seen.add(day)
    clear *= (N-i)/N
print("chance of any match", 1-clear)
```

Given no previous match, i earlier people occupy i different days. The next person must choose one of N − i free days to keep everyone distinct. Multiply those chances, then subtract from 1. At 23 people the result is about 50.7%. Why does a single run without a match fit that prediction?

</details>

<details>
<summary>10 · Approximation — can we replace all those multiplications?</summary>

Imagine splitting one unit of growth into m equal steps, each earning growth on the previous total. Predict whether the result keeps climbing past 3.

```python
from math import exp
for m in (1, 10, 100, 10000):
    print(m, (1+1/m)**m)
N, clear = 256, 1
for k in range(1, 41):
    clear *= 1-(k-1)/N
    estimate = 1-exp(-k*(k-1)/(2*N))
    print(k, round(1-clear, 4), round(estimate, 4))
```

The growth approaches **e**, about 2.71828. Python's `exp(x)` means e raised to x. For a tiny fraction x, e raised to −x is close to 1 − x. Try comparing `exp(-0.01)` with 0.99. Replace each no-match factor this way. Multiplying powers of the same base adds their exponents, and the numerators 0 through k − 1 sum to the pair count. So **P(collision) ≈ 1 − exp(−k(k − 1)/(2N))**. The symbol ≈ means approximately equal. Why does this work best when each occupied fraction is small?

</details>

<details>
<summary>11 · Collision complexity — why does a square root appear?</summary>

Predict which search crosses 50% first. Compare the two columns.

```python
N, clear = 256, 1
for k in range(1, 179):
    clear *= 1-(k-1)/N
    if k in (16, 19, 20, 178):
        print(k, "target", 1-(1-1/N)**k, "any pair", 1-clear)
```

An even chance of a collision leaves half the searches clear. **ln 2** is the power that turns e into 2, so exp(−ln 2) = 1/2. Match the exponents from step 10 to get k(k − 1)/(2N) ≈ ln 2. Multiply by 2N. For large k, replacing k − 1 by k gives k² ≈ 2N ln 2.

A square root asks which positive number multiplied by itself gives that value. Thus **k ≈ √(2N ln 2) ≈ 1.1774 × √N**. For 256 outputs the scale is 16, while the exact first whole attempt above 50% is 20. Why would quadrupling N roughly double the collision work?

</details>

<details>
<summary>12 · Security bits — can you derive the SHA-256 result?</summary>

Start with eight bits. How many bits go in each of two equal halves? Repeat for 256 bits before running this.

```python
from math import sqrt, log
for n in (8, 16, 256, 512):
    N = 2**n
    print(n, "mean target work", N, "approximate 50% collision work", sqrt(2*log(2)*N))
```

Two copies of 2^(n/2) multiply to 2^n. Taking the square root therefore halves the exponent. The 50% estimate becomes **1.1774 × 2^(n/2)**. We describe work on the scale of 2^b evaluations as b bits of security, ignoring constant factors. That gives SHA-256 about **128 bits of generic collision security** under the ideal classical model.

Explain it back without formulas. Why do pairs grow roughly fourfold when you double the inputs? Why does that make early collisions roughly four times as likely? Why would 256 bits of generic collision security require a 512-bit output? Which assumptions would fail if every input landed in just a few boxes?

</details>

## The idea that holds the act together

Here is the move that makes the whole subject tractable, and almost nothing teaches it first.

**Cryptography is not one thing. It is four separate promises, and every real protocol is a specific stack of them.** Confuse two and you build something that looks secure and is not — which is not a hypothetical, it is the single most common cryptographic failure in production software.

(Four promises, and you will build *five* mechanisms to keep them. Which one is the odd one out, and why it needs a mechanism of its own, is the hinge the second half of the act turns on.)

```
   PROMISE                      "did this change?"
   MECHANISM                    a HASH                          lesson 01
   what it does NOT give you    any protection against someone
                                who can change the hash too

   PROMISE                      "who says so?" (shared secret)
   MECHANISM                    an HMAC                          lesson 02
   what it does NOT give you    secrecy. an HMAC hides nothing.
                                and both parties can forge it.

   PROMISE                      "can anyone read this?"
   MECHANISM                    a CIPHER, and then AEAD           lesson 03
   what it does NOT give you    integrity. and the gap is not
                                theoretical -- you will use it

   PROMISE                      "how do two strangers agree on a
                                key, in public?"
   MECHANISM                    DIFFIE-HELLMAN                    lesson 04
   what it does NOT give you    any idea WHO you agreed with

   PROMISE                      "who says so?" (no shared secret)
   MECHANISM                    a SIGNATURE, then a CERTIFICATE   lesson 05
                                and a chain to something you
                                already trust
   what it does NOT give you    a guarantee the holder is honest,
                                or that the certificate is still valid
```

Read the right-hand column downwards and you have the plot. Each lesson's mechanism keeps one promise and leaves a specific hole; the next lesson exists because of that hole. By lesson 06 the stack is complete, and `TLS_AES_256_GCM_SHA384` stops being a magic string and becomes a *sentence naming which mechanism does which job* — which is exactly what it is.

## The one claim to hold onto all act

Nothing in this act is impossible to break. **Everything is merely infeasible, and "infeasible" is a number.**

That is not a caveat, it is the subject. Every guarantee here reduces to "an attacker would have to perform roughly 2^n operations," and every interesting failure in the history of cryptography has been someone discovering that the real n was smaller than advertised. So the habit this act builds is arithmetic rather than faith: when something claims 256 bits of security, the useful question is *256 bits against which attacker* — and lesson 01 finds, in one line of arithmetic, that the honest answer sometimes has to be renegotiated downwards.

You will break one thing yourself, with two commands, on your own machine.

## The lab for this act

**No cluster.** For the first time since Act IV, nothing here needs `kind`, `kubectl` or a container. Everything runs on your own machine with tools you already have:

```bash
openssl version                 # 3.x; the output format changed at 3.0, and it matters below
printf 'x' | openssl dgst -sha256
xxd -v | head -1
```

If `openssl` is missing: `brew install openssl` on macOS, or it is already there on any Linux. Two notes that will save you confusion:

- **OpenSSL 3.x prints `SHA2-256(file)=` where 1.x printed `SHA256(file)=`**, and likewise `HMAC-SHA2-256`. This act shows 3.x output. If yours says `SHA256`, nothing is wrong.
- `sha256sum` and `md5sum` exist on Linux and are *not* installed on macOS by default. Where a lesson needs them it uses `openssl dgst` or `shasum`, which are everywhere.
- **macOS's `/usr/bin/openssl` is LibreSSL, not OpenSSL**, even though it reports a version starting with 3 — and this one is not cosmetic. Lessons 01–03 work under it; **lessons 04, 05, 06 and the drills do not**, because LibreSSL has no `X25519` or `ED25519` in `genpkey`, no `-verify_hostname`, and no `-not_before`. So `brew install openssl` is a hard prerequisite for the second half. Check with `openssl version` — you want the words `OpenSSL 3.x`, not `LibreSSL`:
  - **≥ 3.4** for the certificate-expiry experiment in lesson 05.
  - **≥ 3.5** for one line of lesson 06 that is the most interesting output in the act. On an older 3.x that lesson still works and says so.
- One block in lesson 03 needs the Python `cryptography` package — the only third-party dependency in the act. That lesson checks for it and gives you a throwaway virtual environment if you need one.

This is a gentler act than the last two in one way and harsher in another. Nothing you do can break a cluster. But the experiments are **arithmetic you have to actually do**, and skipping the arithmetic leaves you with vocabulary instead of understanding — which is precisely the state you were in at the end of Act III.

## The lessons — read in this order

- **01 · [A function that destroys information on purpose](01-hashing.md)** — why "did this change?" is answerable without comparing anything, and how to break MD5 by hand in two commands.
- **02 · [A hash only certain people can compute](02-hmac.md)** — forge a signed API request without the key, then derive HMAC as the shape that stops you.
- **03 · [Unreadable is not the same as unchangeable](03-ciphers.md)** — turn `role=user` into `role=root` inside AES-CBC without the key, then build the missing half out of lesson 02.
- **04 · [Agreeing on a secret in public](04-key-exchange.md)** — why pre-shared keys were a dead end, why that was not a tautology, and the one thing a key exchange can never tell you.
- **05 · [A claim someone else vouched for](05-certificates.md)** — be a certificate authority for ten minutes, then find out that the same file verifies or fails depending only on a list you chose.
- **06 · [The lock, opened](06-tls-opened.md)** — nothing new is introduced; a real TLS 1.3 handshake is narrated against a CA you built, and `TLS_AES_256_GCM_SHA384` becomes a sentence.
- **07 · [The certificate that expired on a Saturday](07-the-certificate-that-expired-on-a-saturday.md)** — a chain lives as long as its shortest link: expire an intermediate, renew it two ways, and and meet the client whose own file holds the old one.
- **07b · [Every copy of a certificate](07b-every-copy-of-a-certificate.md)** — one connection that a leaf-only monitor calls healthy and a verifying client rejects, the two places a stale copy hides, and the client that exits 0 on a dead chain.

Then: **[test yourself](test-yourself.md)** (23 questions) · **[diagnose it](diagnose.md)** (6 drills).

When you want to look something up rather than learn it, that is what [the instrument panel](../../reference/index.md) is for — [the map](../../reference/where-it-lives.md) ties every tool to the piece of kernel state it reads, and [the grammar](../../reference/under-the-hood/grammar.md) is the page that lets you work out a command nobody showed you.

## What breaks here

Three shapes, and unlike the previous two acts, none of them announce themselves.

**A mechanism keeping the wrong promise.** Encryption is not integrity. A hash is not authentication. Both of those sound like pedantry, and they read completely differently once you have performed the attack that separates them — which is lesson 03's job, and is the reason the table above spends a line on what each mechanism does *not* do. The rule underneath: you can never patch a missing promise with a mechanism that keeps a different one.

**A number that turned out to be smaller.** Every guarantee here is a work factor, and work factors erode — from cryptanalysis, from faster hardware, and from a birthday bound that quietly halves your bits the moment your problem changes from "find *this* collision" to "find *any* collision." MD5 and SHA-1 were not broken by anyone being wrong about the mathematics. They were broken by the numbers moving.

**A key that outlived its safety.** Nothing in cryptography expires on its own. A key is a file, a certificate is a document with a date on it, and neither of them stops working the day it should. Act III noticed this and asked what watches the clock; Act VI showed you a cluster doing it. This act explains why the answer cannot be "nothing."

> **The question to carry forward:** every lesson here ends with a mechanism that works and a hole it cannot fill. So when you meet a security claim anywhere — in a protocol, a cloud service, a code review — the useful question is not "is this encrypted?" It is: **which of the four promises is this making, and which one is everybody assuming it makes?**
