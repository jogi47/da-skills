# Where each instruction belongs

Each fact has one home. Everything else that needs it points there.

| What it is | Home | Always loaded? |
| --- | --- | --- |
| A rule that applies to most tasks anywhere in the project, a judgment call no tool can make | root instruction file | yes |
| A rule that applies only inside one repo or folder | that folder's rule file (its master, where masters are symlinked) | when the agent works there |
| A rule restated so a host that does not load the root still sees it | the repo file, marked as a restatement of the root, kept word for word | yes, by design |
| A procedure with steps (run the app, verify a change, seed data, release, hand off a ticket) | a project skill whose description says when it applies; or a doc reached by a pointer line | no |
| Reference facts: what the project is, setup, commands, ports, hosts, environments, folder map | the repo's `README.md`, reached by a pointer line; a page under `docs/` when the README would grow past what a person reads | no |
| Domain words | the project's glossary, reached by a pointer line | no |
| Something that must never happen | a permission, hook, lint, type or test (see `/correct`, `/tune-permissions`); the instruction file keeps a one-line why and a row in its enforcement table | no |
| Facts about the person or this machine | memory, or a git-ignored local file | yes, but small |
| History, decisions and why something changed | plans, decision records, commits | no, never in instructions |
| Behaviour shared by every project | `~/.claude/CLAUDE.md` or a global skill | yes |

## The README

Agents open `README.md` early in most repos, and people keep it current because they read it too. That makes it the
best home for reference facts, and the reason the instruction file can stay short.

- The instruction file keeps rules and judgement calls; the README keeps facts. One pointer line joins them: "Before
  running or setting up anything, read `README.md`: it lists the commands, ports and environments."
- A README receives moved text only once it is current. Check its commands against `package.json` scripts, Makefile
  targets and the CLI's own help, and its paths against the files (`inventory` gives `unknown-script`, `missing-path`
  and the build or script commits since its last change). A fact moved into a stale README is worse than one left
  where it was.
- Text in both the README and an instruction file gets one home, the README for facts.
- People read the README: no agent-only rules, no internal wording, nothing the project keeps out of committed files
  or away from a client who can see the repository.

## When the project limits what committed files may say

Some projects keep agent rules out of anything committed (a git-ignored rules file), or forbid a repo's rules from
naming the workspace. Then:

- Moved rules go to a local skill or a git-ignored note, never to a committed doc.
- Only neutral reference facts go to the README or committed docs.
- Pointers run one way, from the rules file to the docs. A file that may not point back can only drop text another
  loaded file already carries.

## Pointer lines

A pointer replaces moved text. It names the trigger first, then the file, then what the file decides, so an agent
knows when to open it without opening it to find out.

- Good: "Before changing a database schema, read `docs/readme-docs/migrations.md`: it says which repo owns each
  migration and how to roll one back."
- Weak: "See `docs/readme-docs/migrations.md` for more information."

Group pointers in one short "Where to look" table near the top of the file when there are more than five.

## Writing for an agent

- Imperative and specific: the command, the path, the tool, exactly as the agent will type it.
- The reason in a clause when the rule is not obvious; an agent follows a rule it understands in cases the rule did
  not foresee.
- Tool names conditional on the host when hosts differ: "Search with the Grep tool where the session has one;
  otherwise `rg`."
- One term per thing, the same in every file (the project's glossary decides).
- No history: "now", "previously", "since the move", dates of changes, ticket numbers.
- The rules agents break most sit highest in the file.
- When two files must disagree (a repo overrides the workspace), the narrower file says so and names the rule it
  overrides.

## Skills

- The description is the trigger. It says what the skill does and when to use it, with the words a person or a
  task would use. A model-invocable skill whose description lacks "when" is rarely picked.
- Two skills whose descriptions match the same request need a sentence in each saying which one wins.
- `SKILL.md` is a router: steps and decisions. Long reference material goes in `references/` and is linked from the
  step that needs it.
- A skill that the instructions tell agents to use but that is manual needs its path in the instruction, because the
  Skill tool cannot load it.
