---
name: agent-trust-audit
description: Rate how far a repository lets you trust the coding agents that work in it, layer by layer, in any language or stack. Scores seven layers out of 10 (codebase shape, static analysis, testing, formal methods, runtime, the feedback loop, agent judgment), each with the evidence found and what is missing, then an overall score and the fixes that buy the most trust for the effort. A standard-library script collects the evidence (configs, linters, test kinds, suppressions, CI and hook steps, observability libraries, agent rule files) without running anything; the agent reads the files it points to and scores with a fixed rubric. Use when asked to rate, grade or audit a codebase for agent safety or trust, to compare a repository against the trust pyramid, or to re-run an earlier rating and show what changed.
disable-model-invocation: true
---

# Agent trust audit

![The trust pyramid: seven layers, cheapest and most trusted at the top](assets/pyramid.svg)

An agent's change is trustworthy to the degree that something other than the agent checks it. The
pyramid orders those checks by cost. The top layers (the shape of the code and static analysis) are
cheap, run on every edit and cannot be argued with. The bottom layers (prose rules and human review)
are expensive, run late and depend on someone paying attention. A repository earns trust by pushing
every rule as high up the pyramid as it can go: a rule that a type, a lint rule or a test could
enforce should not live only in an `AGENTS.md`.

This skill rates a repository against the seven layers and says what to move up.

## The seven layers

1. **Codebase shape**: the right thing is the easy thing. Strict types, illegal states that cannot
   be written down, deep modules with clear boundaries, codemods for repo-wide changes, no dead code
   or legacy API for an agent to copy.
2. **Static analysis**: problems caught before anything runs. Type checking, type-aware and custom
   lint rules, formatters, import and architecture boundaries, dead code and unused-export detection.
3. **Testing**: behaviour checked on examples. Integration and end-to-end tests over unit tests,
   snapshot and golden tests, property-based tests and fuzzing, model-based, differential and
   contract tests, mutation testing to prove the tests catch bugs.
4. **Formal methods**: behaviour proved on all inputs. TLA+, Alloy, Lean or Coq, SMT solvers such as
   Z3, design by contract.
5. **Runtime**: what happens in production. Assertions and invariants in running code, deterministic
   simulation and record-replay, logging, tracing, error tracking, feature flags, canary releases.
6. **Feedback loop**: what makes the layers above usable by an agent. CI gates, hermetic and
   reproducible builds, sandboxed environments, fast scoped test loops, evals for model features.
7. **Agent judgment**: rules, skills, prompts and code review, kept for what no tool above can
   decide.

## Steps

### 1. Find the target and its rules

The target is the path the user gave, or the current repository. Read its rule files (`CLAUDE.md`,
`CLAUDE.local.md`, `AGENTS.md`, `.cursor/rules`, `.github/copilot-instructions.md`, and those in a
workspace folder above it), its `README` and its main manifest. Some evidence (a world tool, a
verification CLI, a seed system) is named only there.

### 2. Run the scan

```bash
python3 <skill-dir>/scripts/trust_scan.py <repo-path>
```

It lists the files git tracks (plus untracked files git does not ignore, plus git-ignored agent rule
files and project skills) and reports, per layer, which signals it found and where: strict compiler
flags, linters and whether they use types, custom lint rules, boundary rules, dead code tools, test
files by kind, property, fuzz, mutation and contract tooling, observability and flag libraries,
health checks, CI and hook steps, soft CI gates, suppressions by kind and the largest source files.
A folder of repositories (no manifest of its own, child folders with `.git`) is scanned one child at
a time; `--single` scans it as one project. `--json` gives the same data for a script.

The scan is evidence, not a verdict. It reads names and config text, so it can miss a tool set up
in an unusual place, and it can count a word in a config that means something else.

### 3. Confirm by reading

For each layer, open the files the scan points to and confirm what they do. At the least:

- the base compiler or type-checker config, and every lint config (look for custom rules, boundary
  rules and the reason written next to each);
- every CI pipeline file, step by step: which checks gate a merge, which are soft or skipped, which
  run only locally;
- the hook config, to see what runs before a commit and a push;
- a sample of tests of each kind: do integration tests hit a real database or service, do any tests
  derive expectations from the requirements rather than from the code;
- the logging, error-handling and configuration modules, for what production would show;
- the rule files and skills: count the rules that only prose enforces and could be a check.

Delegate this to a read-only subagent when the repository is large; give it the scan output and this
step's list.

### 4. Score each layer

Use [references/rubric.md](references/rubric.md): anchors for 0, 3, 5, 7 and 9 to 10 per layer, the
weights for the overall score and how to adjust them for the kind of system. Score what is there
now, not what is planned. Every score needs evidence: a file path, a count or a config line.

Do not penalise a layer that the system does not need. Formal methods for a CRUD app with a simple
workflow scores low but carries little weight, and the report says the low score is fine.

### 5. Report

Lead with the overall score and one sentence on where the repository is strongest and weakest. Then:

1. A table: layer, score out of 10.
2. Per layer: **Good** (what is there, with paths) and **Missing** (what would raise the score).
   Name the single biggest gap where there is one.
3. **Top fixes**, five at most, ordered by trust gained for the effort. Prefer moves up the pyramid:
   a prose rule that becomes a lint rule, a manual check that becomes a CI gate, an example test set
   that becomes a property test.

Reply in chat by default, in the user's chat style. When the user asks for a file, or passes `save`,
write the report to `docs/audits/agent-trust-<YYYY-MM-DD>.md` in the target repository (or the path
they name) in plain prose, following `~/.claude/skills/writing-standard/SKILL.md` (read the file) when it exists.

### 6. Compare with an earlier rating

When an earlier report exists (in `docs/audits/` or a path the user gives), show each layer's old and
new score and the evidence behind every change. A score that dropped needs a cause.

## Rules for the audit

- Read only. The scan runs no tests, builds or package managers; the audit does not edit the target.
  Running the test suite is not needed to score it.
- Keep client or private details out of any report written to a shared place.
- Do not round up for intent: a rule written in prose that the code does not enforce counts under
  layer 7, not under the layer it describes.
- Name the cause when a check exists but does not gate anything (local only, `continue-on-error`,
  skipped on pull requests): it scores lower than a check that blocks a merge.

## Files

- `scripts/trust_scan.py`: the evidence scan (Python 3 standard library).
- `references/rubric.md`: score anchors, weights and the tools that count per stack.
- `assets/pyramid.svg`: the diagram above.
- `tests/test_trust_scan.py`: run with `python3 -m unittest discover -s tests` from this folder.

## Credit

The idea of ordering trust checks as a pyramid by cost comes from Lauren Tan's (`@poteto`) "poteto
pyramid" slide, "how do i trust my agents more?". The diagram here is redrawn; the seven layers and
the scoring rubric are this skill's own.
