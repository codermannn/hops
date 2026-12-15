# Act VIII — Trust on an untrusted wire

Five acts ago you were handed a lock and told, in as many words, not to look inside it:

> *"Notice what you just did: you used the lock, read its label, and trusted it — but you never looked inside. What is a 'cipher suite' actually doing? How does `TLS_AES_256_GCM_SHA384` turn a wire that any router can read into a secret only two endpoints share, when they've never met and the whole handshake crossed the network in the clear? How can a signature prove a stranger's identity?"*

That was [the TLS lesson](../act-03-the-internet/05-tls.md), and it named the hole it was leaving. This is the act that fills it.

You have not been idle in the meantime, and it has not been wasted. You have driven TLS, terminated it at an Ingress, read a certificate chain with `openssl s_client`, found a private key sitting in a Secret, and watched a cluster mint certificates for its own components. Every one of those was a *use* of something you could not yet explain. **The question this act answers is not "what is cryptography" but "what exactly was I trusting?"**

## Preface — The mathematics behind hash security

Tear a piece of paper into four equal pieces. Draw a dot on three of them. Draw a star on the fourth.

```text
[ ● ]   [ ● ]   [ ● ]   [ ★ ]
```

Fold them alike, put them in a bag and give it a good shake. Reach in without looking.

**What could you see when you open your piece?**

A dot or a star. Two possibilities.

**If you had to bet your last biscuit, which would you pick?**

Probably the dot. Spread the pieces out again. Point to every piece that would win you the biscuit if you picked “dot”. Now do the same for “star”.

Three ways to win. One way to win. Yet there are still only two pictures to choose between.

That little puzzle will take us all the way to a question about computers. Why is it so much easier to find **two files that share a fingerprint** than to find **a file with one particular fingerprint**?

### What could happen? How likely is it?

Imagine that each piece is just as easy to pick as any other. Each gets one equal share of the chance. There are four pieces, so each share is a quarter.

| What you ask for | Pieces that would do it | Chance |
| --- | --- | --- |
| A star | ★ | 1 out of 4, or 25% |
| A dot | ● ● ● | 3 out of 4, or 75% |
| Either picture | ● ● ● ★ | 4 out of 4, or 100% |
| A moon | None | 0 out of 4, or 0% |

**Possible** means there's a way it could happen. **Probability** tells you how much of the chance it gets. The little mark % means “out of a hundred”. A quarter of a hundred is 25.

Draw a star over one dot. Did you make a new picture possible? Did you make a star more likely?

You still have dots and stars. Now two pieces out of four win for each picture. **The list of possibilities stayed the same while the probabilities changed.**

One more twist. Suppose the star is on a piece so big it catches your fingers most of the time. Can you still work out its chance just by counting pieces? You'd need to know how often your fingers catch it. Counting works when the things you count have equal chances.

### Give each piece a name

Go back to three dots and one star. Someone wants to know *which* dot you drew. How could you tell them?

Draw two little lamps on the back of each piece. An empty circle means off. A filled circle means on. Give each piece a different pattern.

```text
picture       ●      ●      ●      ★
lamps        ○ ○    ○ ●    ● ○    ● ●
short name    00     01     10     11
```

Now “I drew 01” tells us exactly which piece you got. Read that as “off, on”. Each place that can hold a 0 or a 1 is called a **bit**.

Try the next three games with your finger on the page. Each opens to show the reasoning. The Python experiments are optional. To run one, save its block as `experiment.py` and run `python3 experiment.py` in a terminal in that folder. Each runs on its own on your computer.

<details>
<summary>01 · Add a third lamp. How many names can you make?</summary>

Take each old name and make two copies. End one in 0 and the other in 1.

```text
00 → 000  001
01 → 010  011
10 → 100  101
11 → 110  111
```

Four old names, two endings each. That's eight. This is why we multiply. You can point to both children of every old name.

```python
names = [""]
for lamp in range(1, 4):
    longer = []
    for name in names:
        longer.append(name + "0")
        longer.append(name + "1")
    names = longer
    print(lamp, *names)
```

What if the last lamp is broken and always off? Cover the right column. Only four names remain. The extra lamp helped because it gave us a choice.

</details>

<details>
<summary>02 · How many names can eight lamps make?</summary>

Start with one blank piece. Double the number of names each time you add a working lamp.

```text
lamps    0   1   2   3   4   5   6    7    8
names    1   2   4   8  16  32  64  128  256
```

Writing 2 × 2 × 2 × 2 × 2 × 2 × 2 × 2 gets tiresome. We write **2⁸** instead. The raised number, the **exponent**, tells you how many twos you multiplied. Python writes it as `2**8`.

```python
for lamps in range(9):
    print(lamps, 2**lamps)
```

Four lamps give 16 names. Add one lamp and you get 32. Add a whole second row of four and each of the 16 first rows can go with any of 16 second rows. That's 16 × 16 = 256. Doubling the number of lamps squares the number of names.

</details>

<details>
<summary>03 · Turn it around. How many lamps do you need for 32 pieces?</summary>

Find 32 on the bottom line above. Look up. Five lamps.

A **logarithm** asks that question backwards. Read **log₂ 32** aloud as “How many doublings take me from one to 32?” The little 2 tells you to double.

```text
2⁵ = 32        I know the lamps. Tell me the names.
log₂ 32 = 5    I know the names. Tell me the lamps.
```

What if a friend brings one more piece? Five lamps are full. Six give 64 names, so 31 go spare. The exact log₂ of 33 lies between 5 and 6. For whole lamps we round up.

```python
pieces = 33
lamps = 0
while 2**lamps < pieces:
    lamps += 1
print(lamps, "lamps give", 2**lamps, "names")
```

Try 257. Eight lamps fall one name short, so you need nine.

</details>

### Put the pieces back in the bag

Keep the four names 00, 01, 10 and 11. Put the star on 11. Shake well, pick a piece, write down its name **and put it back**. Shake again before every pick.

With two lamps we made four names. With four equally likely pieces, the chance of drawing one particular name is **1/4**. Every extra lamp doubles the number of names. If we put one identical folded piece in the bag for every name, that halves the chance of drawing the particular one we want.

| Lamps | Possible names | Chance of one chosen name per draw |
| --- | --- | --- |
| 1 | 2 | 1/2 |
| 2 | 4 | 1/4 |
| 3 | 8 | 1/8 |
| 8 | 256 | 1/256 |

Follow a row in either direction. Powers tell you how many names. Logarithms tell you how many lamps. Equal chances let you turn the count into a probability.

<details>
<summary>04 · Four picks. Must the star appear once?</summary>

Try it. You might draw 00, 00, 01, 10. You might even draw four stars. Putting the piece back lets the same name come up again.

```python
from random import choice
bag = ["00", "01", "10", "11"]
for game in range(10):
    picks = [choice(bag) for turn in range(4)]
    print(*picks, "stars", picks.count("11"))
```

“One in four” describes the chance on each pick. A bag that remembers nothing about your last four turns can't arrange for exactly one star in every group of four.

</details>

<details>
<summary>05 · Three dots in a row. Is the star due?</summary>

Look inside the bag. If you put each piece back, you see three dots and one star. The next pick still has a one-in-four chance. When knowing the earlier picks leaves the next chance unchanged, we call the picks **independent**.

Now keep each dot on the table. After three dots, only the star is left. This time the next pick is certain. The difference is right there in the bag.

```python
from random import choice
bag = ["00", "01", "10", "11"]
print("Pieces available with replacement", bag)
for dot in ["00", "01", "10"]:
    bag.remove(dot)
print("Without replacement", choice(bag))
```

</details>

<details>
<summary>06 · What chance do you have of seeing a star in two picks?</summary>

Put every piece back after each pick. Each row below is a possible first pick. Each column is a possible second pick. Mark a win if either pick gives you 11.

```text
           second pick
           00  01  10  11
first  00   ·   ·   ·   W
pick   01   ·   ·   ·   W
       10   ·   ·   ·   W
       11   W   W   W   W
```

Seven wins out of sixteen equally likely paths. Why not eight? The bottom right corner wins on both picks. It's still only one path.

Here's a trick that works even when the table gets too big to draw. Count the misses. Three of four first picks miss. For each of those, three of four second picks miss. That's 3/4 **of** 3/4, or 9/16. The rest win. One whole table minus 9/16 leaves 7/16.

```python
for picks in (1, 2, 4, 10):
    all_misses = (3/4)**picks
    print(picks, "picks, chance of a win", 1 - all_misses)
```

For **N** equally likely names and **k** independent picks, the same reasoning gives **1 − (1 − 1/N)^k**. Read it from the inside out. One name wins. All the others miss. Multiply the miss chance for every pick. Take those losing paths away from the whole.

</details>

<details>
<summary>07 · If the average wait is four picks, when have half the players won?</summary>

Imagine 64 people playing with separate bags. On average a quarter win on the first pick, leaving 48. A quarter of those win next, leaving 36. Another quarter win, leaving 27. By the third pick, more than half have won on average.

Some unlucky players keep going for a long time. Their waits pull up the average.

```python
from random import randrange
waits = []
for player in range(10000):
    picks = 1
    while randrange(4) != 3:
        picks += 1
    waits.append(picks)
print("average wait", sum(waits) / len(waits))
print("won by pick three", sum(w <= 3 for w in waits) / len(waits))
```

Why is the average exactly four in the model? Call the average wait W. Everyone spends one pick. Three quarters of the time you miss and face the original bag again, with the same average wait ahead. So W = 1 + ¾ × W. Take away three quarters of W from both sides. A quarter of W is one pick. All of W is four.

</details>

### Change just one rule to win much sooner

Keep drawing, writing down names and putting the pieces back. This time **any name you've seen before wins**.

Try the sequence `01, 10, 01`. Did you draw the star? No. Did you get a repeat? Yes, on pick three.

Imagine a computer gives each file a short name called a **hash**. Think of it as a fingerprint. In our game, every time a *new* file arrives we draw a name and write it next to the file. If the very same file comes back, we look up its old name. A real hash function calculates the same answer every time. The bag lets us model how the answers for different files might be spread out.

When **two different files get the same name**, we call it a **collision**. We'll assume each new file gets an independent, equally likely pick. That's the ideal hash model.

<details>
<summary>08 · Why does each new file give you more chances to match?</summary>

Put four files called A, B, C and D on the table. Point at every pair once.

```text
A arrives     nobody to compare with
B arrives     AB
C arrives     AC  BC
D arrives     AD  BD  CD
```

Four files, six pairs. Bring E to the table and you get four more pairs. For the star game E has just one target. For the repeat game, if nobody has won yet, E can match any of four different names.

```python
for files in (4, 5, 10, 20):
    print(files, "files", files * (files - 1) // 2, "pairs")
```

Each of k files can point to k − 1 others. That counts AB and BA separately, so divide by two. We get **k(k − 1)/2** pairs. Ten files give 45 pairs. Twenty give 190, a little over four times as many.

</details>

<details>
<summary>09 · With four names, how likely is a repeat by pick three?</summary>

The first pick is always fresh. Three of four names keep the second pick fresh. If those two differ, only two of four keep the third fresh.

So the chance of staying clear is 1 × 3/4 × 2/4 = 6/16. The other **10/16** have a repeat. Even though each draw is independent, the list of names to avoid grows.

Replace names with birthdays. A shared birthday is a repeat. Assuming independent birthdays and 365 equally likely days, how many people would you invite for an even chance of a match?

```python
for names, picks in [(4, 3), (365, 22), (365, 23)]:
    clear = 1
    for used in range(picks):
        clear *= (names - used) / names
    print(picks, "picks, chance of a repeat", 1 - clear)
```

At 22 people it's about 47.6%. At 23 it's 50.7%. Nobody had to match *your* birthday. Any two guests could match each other.

</details>

### How big a bag would a computer need?

Imagine 256 names. Finding one chosen name takes 256 picks on average. For a repeat, just 20 picks already give you a better than even chance. Where did that enormous difference come from?

<details>
<summary>10 · Can you find the halfway point without guessing?</summary>

Keep the fraction of games that are still clear of repeats. Each pick shrinks that fraction. Stop when half or fewer are clear.

```python
for names in (16, 64, 256, 1024, 4096):
    clear = 1
    picks = 0
    while clear > 0.5:
        clear *= (names - picks) / names
        picks += 1
    print(names, "names need", picks, "picks")
```

You get 5, 10, 20, 38 and 76 picks. Each time we put **four times** as many names in the bag, we need about **twice** as many picks. Try to explain that with pairs before opening the next game.

</details>

<details>
<summary>11 · Why does a square root show up?</summary>

With four times as many names, any one pair is a quarter as likely to match. To make up for that, we want about four times as many pairs. Doubling the picks does just that.

A square root runs squaring backwards. Sixteen rows of sixteen make 256 squares. So √256 = 16. The pair count grows roughly like the square of the picks, so the number of picks needed for a good chance of a repeat grows roughly like **√N**.

Why did we get 20 instead of 16? A square root tells us how the work grows. For the precise halfway point we can use the previous game. Here is a check of the two games side by side.

```python
clear = 1
for picks in range(1, 21):
    clear *= (256 - picks + 1) / 256
    if picks in (16, 19, 20):
        print(picks, "star", 1 - (255/256)**picks, "repeat", 1 - clear)
```

At 20 picks, the star has about a 7.5% chance and a repeat about a 53.3% chance. Same bag, same picks, different question.

</details>

<details>
<summary>Optional maths · Where does the more precise estimate 1.177 × √N come from?</summary>

Look back at the chance of staying clear. With 256 names, the first few factors are 1, then 1 − 1/256, then 1 − 2/256. We need a shortcut for multiplying many numbers just below one.

The number **e** is about 2.71828. One way to meet it is to multiply 1.01 by itself 100 times, then 1.001 a thousand times. As the steps get smaller, the result approaches e.

Python writes e raised to x as `exp(x)`. For small x, `exp(-x)` is very close to 1 − x. At 0.01 you get 0.99005 instead of 0.99. At 0.5 you get 0.607 instead of 0.5. That tells us why the shortcut works best when only a small fraction of names have been used.

Replace each factor by that close neighbour. Multiplying powers of the same base adds their exponents, just as 2³ × 2² = 2⁵. The numbers we add on top are 0 + 1 + 2 and so on up to k − 1. That's the pair count from game 8.

```text
chance of no repeat ≈ exp(−number of pairs / N)
```

The sign ≈ means “about equal”. What exponent gives us half? Just as log₂ asks for an exponent on 2, **ln** asks for an exponent on e. Raising e to ln 2 gives 2. Using the negative exponent gives its reciprocal, 1/2. So we want about N × ln 2 pairs.

For large k, the pair count k(k − 1)/2 is close to k²/2. Double both sides and take the square root.

```text
k² ≈ 2 × N × ln 2
k  ≈ √(2 × ln 2) × √N ≈ 1.177 × √N
```

</details>

<details>
<summary>12 · How can a 256-bit fingerprint give about 128 bits of collision security?</summary>

Watch the units. Our little bag had **256 names**, which took eight lamps. A 256-bit fingerprint has **256 lamps**. It can display 2²⁵⁶ names.

Split the lamps into two rows of 128. Each row has 2¹²⁸ settings. Every top row can go with every bottom row. The two counts multiply to give 2²⁵⁶. So the square root of 2²⁵⁶ is 2¹²⁸.

```python
for bits in (8, 16, 256, 512):
    print(bits, "bits give", 2**bits, "names")
    print("square root of that count", 2**(bits // 2))
```

We describe work on the scale of 2¹²⁸ tries as **128 bits of security**. That's the logarithm question again. How many doublings of the work does it take to get there?

Under the ideal classical model, finding any collision for SHA-256 takes work on that scale. Finding a match for one particular fingerprint takes about 2²⁵⁶ tries on average. The fingerprint stays 256 bits long in both games.

</details>

### Can you teach the game to someone else?

Make eight pieces. Give each a different three-bit name. Draw a star on two of them. Ask a friend which is easiest on the first pick — getting a star, getting exactly 101, or getting a repeat. Explain your prediction before you draw.

<details>
<summary>Check your reasoning</summary>

Two pieces win a star, so its chance is 2/8. Exactly one wins 101, so its chance is 1/8. A repeat is impossible on the first pick because there's nothing to match.

Now put the piece back. On the second pick there's one previous name to match. If the first two names differ, on the third pick there are two. The chance of drawing 101 stays at 1/8 throughout.

That's the whole trick behind the birthday problem. The chosen name stays put. The list of names that would give you a repeat keeps growing until you win.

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
