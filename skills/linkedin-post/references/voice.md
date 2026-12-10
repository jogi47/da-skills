# Voice

The post should sound like Jigar telling a friend how he works. Simple words, short sentences, and
honest about what is not solved. A reader should finish it knowing one thing they could try.

## Simple first

This matters more than anything else in this file. Jigar rejected a draft for sounding clever
instead of clear. Follow Scott Adams' advice from "The Day You Became a Better Writer" (Dilbert
blog, 2007):

- Short sentences. One thought per sentence.
- Everyday words. Write for a reader who is not a developer and is reading on a phone.
- Cut every word that adds nothing ("very", "really", "in order to", "actually").
- Put the person or thing first, then the action: "Agent A changes a table", not "A table is
  changed".
- Do not assume the reader knows the setup. No jargon such as seed, checkout, state, session,
  worktree, migration or teardown. Say what happens instead: "resets the test data", "changes a
  table", "shuts its copy down".
- The first sentence makes the reader want the second. Start with the problem as a plain
  statement, not a slogan.
- Explain with a small example the reader can picture: agent A does this, agent B's test breaks.

Test: read each sentence and ask whether a friend outside tech would understand it the first time.
If not, rewrite it with shorter, plainer words.

## Shape that works

Problem first, then the fix:

1. One or two sentences on the problem.
2. A short example of it going wrong.
3. What it cost (for example, only one agent could test at a time).
4. The fix, in one sentence.
5. How the fix works, in a few short sentences.
6. One thing that is not solved yet.
7. One thing the reader can try.

Other weeks can use a different shape (one rule and why, before and after, a walk-through of one
run), but keep it this simple.

## What makes it sound human

- First person, contractions ("I'll", "doesn't").
- One concrete detail from the real setup that a generic post would not have.
- One thing that is not finished or does not work yet.
- Ends on something the reader can do. Never on a question asked to get comments.

## What makes it sound machine-made (never)

- Hook lines: "Here's what I learned", "Let that sink in", "This changed everything", "Stop doing
  X", "Most developers get this wrong", "Agree?".
- "Here's the secret", "the magic", or anything that sounds like a reveal.
- "I'm thrilled / excited / humbled to share".
- Claims of results with no source: hours saved, percentages, "10x".
- Lessons forced into threes.
- Emoji, arrows, bold text, tagging people.
- More than four hashtags. Put them on the last line.
- Words and shapes banned by the writing standard and the unslop rules.

## Opening

Do not open the same way as any of the last three posts. Week 1 opened "I wanted several coding
agents working on one project at the same time."

## Checklist before saving

1. Every sentence is short and uses everyday words. No jargon.
2. Every fact is in `sources.md` with the file it came from.
3. Nothing in it is invented: no incident, number, timing or feeling Jigar did not give. An
   example of what can go wrong is fine when it is written as an example.
4. No private names (see Privacy in `SKILL.md`).
5. Opening and image layout differ from last week's.
6. One limit or open problem is in it.
7. A reader can name one thing to try.
8. Read aloud, it sounds like a person talking, not a brochure.
