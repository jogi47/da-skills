# Report format

## Severity

| Level | Meaning |
|---|---|
| Critical | anyone can read or change other people's data, or take over an account, with no special access |
| High | a real attacker gains meaningful access, or a whole feature is bypassable, with a small precondition |
| Medium | a weakness that needs another bug, a shared device, a targeted guess or a narrow condition |
| Low | information disclosure or hardening gap with little direct gain |
| Info | observation or context, no action required |

Score by what the attacker gets. A missing header is info. A missing header that enables a session
theft is not.

## Structure of `report.md`

1. **Header**: target, date, tester, mode and authorisation.
2. **Scope and method**: what was tested, what was deliberately not done and why.
3. **Summary table**: id, severity, one line.
4. **What is already in good shape**: the probes that passed, so the user knows the coverage is real.
5. **Findings**: one section each with the fields below.
6. **Attack paths worth a deeper pass**: the hypotheses that need a second tenant or an explicit yes.
7. **Reproduction**: the commands that produce the evidence, with secrets removed.
8. **Limits**: accounts, roles, surfaces and scans that were not covered.

## A finding

```markdown
### SEC-01 Medium: short title that names the weakness

**Where:** route, header, cookie or component.

**Evidence:** what was seen, quoted, with the status code and the request that produced it.

**How it can be used:** who, what they gain, what stops them today.

**What to change:** the smallest durable fix.
```

Rules:

- No secrets, cookies, tokens, keys, names, emails or phone numbers, in the text or in a screenshot.
- Quote status codes and headers exactly.
- Say "not tested" rather than "secure" when a probe did not run.
- Keep the impact in plain language; a school business manager should understand the medium findings.
- Do not pad the report with scanner output. If a probe passed, it belongs in one line, not a section.

## HTML

`scripts/render_report.py report.md` writes `report.html` beside it, with every section, table and code
block styled, self contained and safe to share. It refuses nothing, so review the Markdown for secrets
first.
