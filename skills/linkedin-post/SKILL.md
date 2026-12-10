---
name: linkedin-post
disable-model-invocation: true
description: Write Jigar's weekly LinkedIn post about one small part of his agentic development workflow, with one 1200x1200 image ready to upload. Reads the posts folder to see which topics are done, picks the next one (or the one named in the arguments), takes every fact from his real setup, writes the post in his own voice, draws the image in the series' house style, renders it to PNG, checks the wording and records the post in the folder. Only the user starts it.
---

# LinkedIn post

One run makes one post: `post.md` and `image.png` (with its `image.svg` source) in a new folder,
and an updated topic list. Jigar posts it himself. Never post, schedule or open LinkedIn.

Arguments are optional: a topic name or a few words about a new topic. With none, take the next
topic from the list. `posted` followed by a week number or topic (for example `posted 1`) only
records that week as posted and makes no new post.

## The posts folder

`$LINKEDIN_POSTS_DIR`, or `~/linkedin-posts` when that is unset.

```
~/linkedin-posts/
  topics.md                       the list: every topic with its status
  week-01-disposable-sessions/
    post.md                       the text to paste
    image.svg                     image source
    image.png                     the image to upload
    sources.md                    each fact in the post and where it came from
```

If the folder or `topics.md` is missing, create them from `assets/topics-template.md` and tell
Jigar.

`topics.md` has one table with the columns Status, Topic, Angle, Drafted, Posted and Folder.
Status is `todo`, `drafted` (files made, not on LinkedIn yet) or `posted`. Only Jigar knows when a
post went out, so the skill never sets `posted` on its own guess: it asks (step 1) or acts on
`posted <week>`, and writes the date he gives, or today's date when he gives none, in Posted.

## Steps

1. **Read the folder and settle what went out.** Read `topics.md`. If any row is `drafted`, ask
   Jigar one question naming those weeks: which of them are on LinkedIn now? Mark the ones he names
   `posted` with their date, and leave the rest `drafted`. Then read the `post.md` of the last three
   weeks. Note how each one opened, its format (list, short story, before and after, one rule) and
   its image layout, so this week is different in at least two of those.
2. **Pick the topic.** The one in the arguments, else the first `todo` row. If two or more weeks
   are still `drafted` after step 1, say so in one line before writing another, since the queue is
   growing. If fewer than three `todo` rows would be left, add new ones from the sources in step 3
   and list them in the closing message.
3. **Collect real facts.** Only from Jigar's own setup: `~/.claude/CLAUDE.md`, the skill folders
   in `~/playgrounds/da-skills/skills/` (and the skills linked in `~/.claude/skills/`), the memory
   folder of the current project, project `CLAUDE.md` files, `~/.claude/settings.json` hooks and
   recent git history. Write each fact the post uses into `sources.md` with its file. Never invent
   an incident, number, timing, saving or feeling. If the post needs a real moment that the files
   do not hold, ask Jigar one question for it, or write the post without one.
4. **Write the post.** Follow `references/voice.md`. 150 to 300 words.
5. **Check the words.** Run the writing-standard checker and fix every finding:
   `python3 ~/.claude/skills/writing-standard/scripts/check_writing.py <folder>/post.md`.
   Then read the post against the rules in `~/.claude/skills/unslop/SKILL.md` and the checklist at
   the end of `references/voice.md`. The checker cannot see sentence shapes, jargon or invented
   claims.
6. **Draw the image.** Follow `references/image-style.md`, starting from `assets/template.svg`.
   Render it with `scripts/render_png.sh <folder>/image.svg` (writes `image.png` beside it), then
   open the PNG and look at it: clipped text, collapsed spacing and overlaps only show there. Check
   its words too: `python3 <checker> --format html - < <folder>/image.svg`.
7. **Record it.** Set the row to `drafted`, with today's date in Drafted and the folder name. Folder name:
   `week-NN-<short-slug>`, NN one higher than the last week.
8. **Hand it over.** Send `image.png` and `post.md` to Jigar, and put the post text in the reply
   so he can copy it. Say which topic is next.

## Privacy

The post is public. No client, product or company names, hostnames, machine names, repository
names, ticket numbers, email addresses, tokens or screenshots of real data, unless Jigar names one
for this post. Use plain descriptions: "a spare Mac", "the backend's own seed tool", "my test
launcher".
