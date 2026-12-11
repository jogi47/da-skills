---
name: security-audit
description: Run a read-only security audit of a web product the user owns, from the outside in, and deliver one report covering transport, headers, the browser client, the API surface and the third-party back end. Finds what an attacker could reach, shows the evidence, explains how each weakness would be used and what to change. Includes a passive scanner, a check list with per-layer probes and a report renderer. Use when asked for a security audit, security scan, penetration test, vulnerability report, 360 security review, API exploitation review, or "how could this be attacked" on a site or API, and when turning that audit into a repeatable check for a product.
---

# Security audit

One report, one pass, outside in. This skill audits a product the user owns or is authorised to test,
without damaging it and without touching other people's data. The output is a single report the user
can act on: what was checked, what is weak, how it would be used, and what to change.

Read this whole file first. `references/checklist.md` holds the probes for each layer.
`references/report-format.md` holds the finding shape and severity scale.

## 1. Authorisation gate, before any active request

Confirm in the conversation, in the user's own words:

- the product is theirs, or they have written permission to test it;
- the base URL, and whether it is production, staging or a throwaway environment;
- one test account per role, and whether creating test data is allowed.

If the product is live and the user only says "test it", stay read-only: GET requests, one navigation
per page, no writes, no account or role changes. Production writes, destructive tests, brute force,
load tests and anything that reaches another real user need an explicit yes for that specific test,
each time.

If no account is offered, audit only what an anonymous visitor can reach, and say so in the report.

## 2. Rules that always apply

- **No real people's data.** Use only the test account's own records. Never read, copy or screenshot
  another tenant's content, even when a test would prove a hole. Report the hole as "needs a second
  tenant to confirm" instead.
- **Never print a secret.** No passwords, cookies, tokens, keys or private URLs in chat, in the
  report, or in screenshots. Say where it was found and how long it was, not what it was.
- **Bound the traffic.** Single requests, a handful per check. Never a word list, never a burst, never
  concurrency. Respect `x-ratelimit` headers and stop when the remaining count gets low.
- **No attack tooling output.** No exploitation frameworks, no payload that changes data, no
  denial of service. Probes must be harmless strings and must be cleaned up.
- **Report the good with the bad.** A report that lists only weaknesses hides the fact that CSRF,
  CORS and TLS were actually checked.
- **State what was not tested.** One account, one role and one machine cannot prove tenant isolation.
  Say that plainly instead of implying the product is clean.

## 3. Phases

Work top to bottom. Phase A costs nothing and needs no account, so it always runs, even when the user
is still fetching credentials.

### A. Surface and transport (no account)

Run `scripts/passive_scan.sh <base-url> [out-dir]`. It records headers, TLS, cookies, robots,
security.txt, source maps and a secret grep over the bundles. Read its output, then look for what it
cannot see:

- Which host and edge sit in front (CDN, WAF, app platform) and whether the API is reachable on
  another hostname.
- Redirects on the login, callback and OAuth routes, and whether any is open.
- Every header the app sends that names a framework, a build or an origin.
- `/.well-known/`, `/api/docs`, `/openapi.json`, `/swagger`, `/metrics`, `/health` and similar, one
  request each.

### B. Client (no account, then the test account)

- Read the bundle: API base, routes, feature flags, third-party hosts, publishable keys, storage keys.
- In a signed-in tab, check cookie flags (`document.cookie` is enough to prove a missing `HttpOnly`),
  `localStorage` and `sessionStorage` key names and sizes, and whether anything sensitive is cached.
- Check the CSP against what the app actually loads. Note the gaps that matter (script-src, object-src,
  base-uri, frame-ancestors), not every policy nit.
- Look for HTML sinks fed by user or AI text, and for a sanitiser. Presence of React internals is not
  evidence; look for app code that passes data into `dangerouslySetInnerHTML` or a markdown renderer.

### C. API (with the test account)

- Map the API from real traffic and from the bundle: method, path, parameters, auth requirement.
- For each endpoint, record what happens with no session, with the test session, and with a valid
  session but a made-up id. `401`, `403` and a not-found are all good answers; a `200` with someone
  else's shape is the finding.
- Check whether CSRF is enforced on state-changing calls, whether CORS reflects an arbitrary origin,
  whether bulk and batch routes validate each item, and whether ids are trusted from the body.
- Test only with clearly fake ids (`11111111-1111-4111-8111-111111111111`) and your own records.

### D. Third-party back end

When the client exposes a BaaS project (Supabase, Firebase, Appwrite):

- Use only the public key the bundle already ships.
- Ask for the API root, the schema, and a table that should not exist. A "secret key required",
  `401` or `42501` is a pass; rows of data are a serious finding. Ask for `limit=0` and a count so no
  other person's row is ever returned.
- Record leaked schema names, exposed RPC functions and open storage buckets.

### E. Depth pass, only with a go-ahead

Every product has a few places where a real hole is likely. List them for the user, with what a
confirmation would require, and run them one at a time after an explicit yes. Typical candidates are
tenant id swapping, mass assignment on batch routes, open redirects and SSRF in provider callbacks,
prompt injection into an AI feature, share-code brute force and session fixation. Each probe must be
reversible and must not read another person's content.

## 4. Finding and reporting

Every finding states:

- **Evidence** that was actually seen, quoted, with the request that produced it.
- **Exploitation**: who could do it, what they would get, and what stops them today.
- **Change**: the smallest durable fix, not a lecture.
- **Severity**: critical, high, medium, low or info, from `references/report-format.md`.

Score by what an attacker gains, not by how the code looks. A readable session cookie is medium on
its own, high once any XSS exists. A public lookup with short codes is medium when the resource behind
it is another teacher's plan. Missing `Permissions-Policy` is info.

Then:

1. Write `report.md` with the sections in `references/report-format.md`: scope, method, summary table,
   what is already in good shape, findings, paths worth a deeper pass, reproduction commands, limits.
2. Render with `scripts/render_report.py <report.md>`, which writes a self-contained HTML beside it.
3. Run `~/.claude/skills/writing-standard/scripts/check_writing.py` on the Markdown if it exists, and fix what it
   flags.
4. Open the HTML and look at it before handing it over.
5. Give the user the counts by severity, the two or three findings that matter, what was not tested,
   and the absolute paths of both files.

## 5. Making it repeatable

When the user wants this as a standing check, keep the product-specific facts in a profile beside the
skill rather than editing the skill: base URL, environments, account keys, known false positives, and
the endpoints that are safe to probe. Re-run phase A on a schedule; run C and D whenever the API or
the dependencies change. Compare against the previous report and show what is new, what was fixed and
what regressed. Never store credentials in the profile: name the login keys, keep the values in the
project's own secret store.
