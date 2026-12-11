# Writing and output for other people

Anything someone other than you reads follows `writing-standard`: pages, artifacts, PDFs, docs, tickets, PR
text and message drafts. The skills below decide the shape; `writing-standard` decides the wording, and its
checker runs before anything is published.

```mermaid
flowchart LR
    Need["Who reads it?"] --> Team["The team"]
    Need --> Client["The client or testers"]
    Need --> Public["The public"]
    Team --> DP["/dev-progress-page<br/>ticket panels, test cases"]
    Team --> ADO["ado-work-items<br/>ticket questions and moves"]
    Client --> RP["/release-pack<br/>release notes and checklist PDFs"]
    Client --> TD["/tappable-doc<br/>branded PDF from Markdown"]
    Client --> CP["/client-page<br/>private link on Cloudflare"]
    Public --> LI["/linkedin-post"]
    DP --> WS["writing-standard<br/>checker before publish"]
    ADO --> WS
    RP --> WS
    TD --> WS
    CP --> WS
    LI --> WS
```

## The skills

| Skill | Use it for |
|---|---|
| `writing-standard` (manual: read `~/.claude/skills/writing-standard/SKILL.md`) | the wording rules and `scripts/check_writing.py`; a publish hook blocks pages with HARD findings |
| `/unslop` | stripping machine-written patterns from a draft, rule by rule |
| `/dev-progress-page` | a sprint or release progress page: one panel per ticket, test status per case, screenshots |
| `ado-work-items` | sprint summaries, ticket questions, status moves and the QA handoff, read-only unless asked |
| `/release-pack` | two client PDFs: release notes, and a checklist of how to try each change; every commit is accounted for |
| `/tappable-doc` | any Markdown turned into the Tappable-branded PDF |
| `/client-page` | an HTML page at a private link for people without Claude, with optional saved answers |
| `/linkedin-post` | the weekly post on one part of the agent workflow, with its image |

## Rules that always apply

- UK spelling, no em-dashes, none of the banned words, no slogan sentences.
- Client material never carries prices or commercial terms unless you put them there yourself.
- Bug hunt reports, backlogs and security findings stay internal: never in a product repository the client
  can read, never on a client page.
- Run the checker and fix every HARD finding before publishing.

## Reading material in

| Skill | Use it for |
|---|---|
| `/slack-digest` | a Slack channel's history, read with an existing token |
| `/defuddle` | a web page as clean Markdown |
| `/video-context-transcriber` | a local recording as a transcript with frames |
| `/wizard` | a step-by-step script for steps only a person can do (dashboards, secrets, cut-overs) |
