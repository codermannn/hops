# How I learn

*A log of how this reader learns, kept general on purpose: no lessons, no topics, no quoted
questions. It records ways of learning, not things that were confusing.*

**When to use it.** Read it first whenever the reader is confused, and before writing or rebuilding
anything they will read. Ask of each pattern: could this explanation trigger it? Fix that before
sending, instead of waiting for the question.

**When to change it.** Add a pattern only when a confusion shows a new way of learning, or sharpens
one below. Never add a topic, a lesson name or a quote. Keep each pattern to a few lines.

---

## Before you send: check the figures

Every size the reader is told comes from `data/figures.json` (`python3 tools/gen_figures.py`); never
type one from memory. The same file gives the signals below, so no pattern is checked by feel alone.
Run `python3 tools/gen_figures.py --lesson <path>` before editing a lesson and again after: it
prints that lesson's words, diagrams, snippets and outputs beside its act's median.

| Pattern | Signal to read | If it is off |
|---|---|---|
| 1 map first | diagrams, and the counts the lesson states | a lesson that sets look-alikes apart with no diagram or table: add one |
| 3 real output | snippets against outputs | far more snippets than outputs: a command with no real output shown |
| 5 density | words well past the act's median or 2,000 | split the lesson rather than compress it |
| 7 only this chat | diagrams and tables you can paste into a reply | an answer that points at a file instead of showing it |

A signal is a prompt to look, not a rule: an answer the figures flag can still be right, and one they
pass can still be wrong. After an edit, run `gen_figures.py` so the quoted figures move with it.

---

## Patterns

**1. Needs a map of the things before how they behave.** Names, counts and locations come first.
When two things share a name, a place or a kind, they get merged, and nothing after lands until the
map is right.
→ Set look-alikes side by side: what each is, how many there are, where it lives, how to list it.
Say when two things are the same kind of object with different jobs. When a family of things
will arrive one at a time across many lessons, name the whole family early: what each is in a line,
the one way to look at any of them, and a link to where each is taught in depth. Lay out that map
before any failure involving those things: show what exists and what one looks like, then break it.
When a field holds another thing's name, say it is only a pointer, show the thing it points at,
and if two pointers seem to say the same thing, show the case where they differ.

**2. Won't accept "it just knows".** When something reacts to something else, the reader wants to
know where that fact is recorded, who wrote it and who reads it, and expects earlier material to be
recalled rather than assumed.
→ Name the chain (who writes it, where it is kept, who reads it) and carry it into the opening of
what comes next.

**3. Learns by running it, and treats every token as meaningful.** Everything is typed and the
output reread. A flag with no reason, a number with no origin, or output that differs from what was
promised stops progress.
→ Give every flag and number a few words on why it is there. Show the real command and its real
output; never describe them.

**4. Asks "why this one?" of every choice.** A tool or option with no real-world use case, or no
reason over the obvious alternative, reads as arbitrary.
→ One concrete case, or one sentence on why not the obvious thing.

**5. Low tolerance for density and jargon.** Several ideas in one sentence, a table that needs the
prose to make sense, or a figure of speech gets "simplify".
→ One idea per sentence, plain verbs, tables that read on their own.

**6. Does not carry setup between sessions.** Mechanics from earlier (how to reach something, where
something lives) are gone by the next time, and the reader wants to know what is worth remembering
at all.
→ Repeat the one command a section depends on where it is used, and say when a detail is for
looking up rather than remembering.

**7. Works only in this chat.** The reader does not open the repository. Anything that matters has
to be said here, in short plain steps, with a small table or diagram and real output.
→ Answer in the conversation; do not point at files.
