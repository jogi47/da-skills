# Project health audits

Audits look at a whole repository or workspace rather than one change. Run them now and then, not on every
task. Each one reports first; fixes follow only after you agree, and most land through the normal flow in
[building-a-change.md](building-a-change.md).

```mermaid
flowchart TB
    Q["What worries you?"] --> A1{"Can I trust agents<br/>working in this repo?"}
    Q --> A2{"Are the tests any good?"}
    Q --> A3{"Is the code shaped well?"}
    Q --> A4{"Do agents keep<br/>making mistakes?"}
    Q --> A5{"Are the docs current?"}
    Q --> A6{"Is it secure?"}
    A1 --> T1["/agent-trust-audit<br/>/fast-feedback-loop"]
    A2 --> T2["/test-audit"]
    A3 --> T3["/improve-codebase-architecture<br/>/agent-proof-architecture"]
    A4 --> T4["/correct, /trap-hunt<br/>/tune-permissions<br/>/tune-instructions<br/>/opencode-parity"]
    A5 --> T5["/doc-tidy, /project-manual<br/>/agent-workflow-map"]
    A6 --> T6["/security-audit"]
```

## The audits

| Skill | Looks at | Run it |
|---|---|---|
| `/agent-trust-audit` | seven layers scored out of 10: code shape, static analysis, tests, formal methods, runtime, feedback loop, agent judgement | once per project, then after big tooling changes |
| `/fast-feedback-loop` | how fast an agent's edit and check loop is: scoped tests, watch-mode traps, caches | when a repository's checks are slow or hang |
| `/test-audit` | every unit test graded good, weak, pinned, duplicate or flaky, with an action per file | after a burst of new tests, or when CI is slow or flaky |
| `/improve-codebase-architecture` | places where a module could be deeper, as an HTML report | when an area keeps getting harder to change |
| `agent-proof-architecture` | the rules that make the wrong change fail | loads itself mid-task; also as a review of a repository |
| `/trap-hunt` | traps across every repository, with a baseline that only falls | monthly; see [open-work-loop.md](open-work-loop.md) |
| `/correct` | one mistake agents repeat, turned into a guard (architecture, type, lint, test) | each time you correct the same thing twice |
| `/tune-permissions` | permission prompts and risky calls from the project's own history, in both directions | when agents keep stopping for the same prompts |
| `/tune-instructions` | every instruction file, skill, tool and MCP server an agent meets, checked against the tools it has and the project's own history; proposes trims, moves behind pointer lines and new rules, then applies the ones you pick | when instruction files have grown long, or agents ignore a rule or a tool |
| `/opencode-parity` | what Claude obeys in the project (instruction files, ask and deny rules, hooks, MCP servers, skills) against what OpenCode in T3 obeys; writes the machine-local OpenCode config from Claude's files and proves it with a live OpenCode run | when a project starts being worked on from T3, and after its CLAUDE files, settings, hooks or MCP servers change |
| `/doc-tidy` | plans and audits, each given a status backed by git and PRs; plans archived once merged, unfinished ones listed by status in the plans README | when docs pile up without a status |
| `/project-manual` | the developer and product manuals, rewritten only where code changed | after features change |
| `/agent-workflow-map` | one page of how an agent works under the project's rules, and where rules disagree | after rule files, hooks or permissions change |
| `/tidy-tmp` | the `tmp/` layout and finished worktrees | when `tmp/` grows |
| `/security-audit` | transport, headers, client, API and third-party back end, read-only and from outside | before launch, and after sign-in or access changes |

## Formal models

For state machines, retries and races that tests reach badly:

| Skill | Use it for |
|---|---|
| `/create-formal-verification-skill` | a project skill that model-checks the riskiest part of the code |
| `/maintain-formal-verification-skill` | keeping that model true to the code after changes |
| `/statechart` | checking a TLA+ model and drawing it as a statechart, with the shortest path to each broken rule |

## Explaining the code

| Skill | Use it for |
|---|---|
| `/how` | how a part of the code works today |
| `/why` | why it was built that way, from commits and PR discussions |
| `/teach` | both, woven into one explanation of a change or subsystem |
| `/tutor` | learning a new topic over several sessions |
