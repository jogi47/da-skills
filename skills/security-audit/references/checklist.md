# Check list

Grouped by layer. Each item says what a pass looks like and what to record. A failed probe is still
evidence: write "checked, pass" into the report's good-shape section.

## Transport and edge

| Check | Pass looks like | Record |
|---|---|---|
| TLS versions | 1.2 and 1.3 only; 1.0 and 1.1 refused | protocol that answered |
| Certificate | valid, matches the host, covers the subdomains the app uses | issuer, validity, SANs |
| HSTS | `max-age` of a year or more, `includeSubDomains`, `preload` once every subdomain is HTTPS | header value |
| Redirects | login, callback and OAuth routes land on the expected host, no open redirect | final host |
| Edge | know whether a CDN, WAF or app platform terminates the request, and whether the origin is reachable directly | server header, `cf-ray`, `x-do-*` |

## Response headers

| Check | Pass looks like |
|---|---|
| CSP | `script-src` without `unsafe-inline` or `unsafe-eval`, `object-src 'none'`, `base-uri 'none'`, `frame-ancestors` |
| Frame protection | `X-Frame-Options` or `frame-ancestors`, not both missing |
| MIME | `X-Content-Type-Options: nosniff` |
| Referrer | `strict-origin-when-cross-origin` or stricter |
| Permissions | `Permissions-Policy` denies what the app does not use |
| Cache | authenticated HTML is `no-store` |
| CORS | an arbitrary `Origin` gets no `Access-Control-Allow-Origin`, and preflight is refused |

## Cookies and session

| Check | Pass looks like |
|---|---|
| Flag `HttpOnly` | `document.cookie` does not show the session value |
| Flag `Secure` and `SameSite` | set, with `Lax` or `Strict` unless a documented cross-site flow needs otherwise |
| Rotation | value changes at sign-in and at privilege change |
| Logout | the old value stops working |
| Lifetime | a short idle window, with a refresh path that can be revoked |
| CSRF | a state-changing call with the cookie but no token returns `403` |

## Client bundle

Scan for, and report as "found in bundle" without printing values:

- API base, route table, feature flags.
- Third-party hosts: analytics, AI, storage, auth providers.
- Keys: anything beyond a documented publishable key is a finding. PostHog project keys and Supabase
  publishable keys are public by design, so list them as surface, not as a leak.
- Secret-looking patterns: `sk_live_`, `sk_test_`, `AIza`, `service_role`, `BEGIN PRIVATE KEY`,
  long JWTs.
- Source maps: a published `.js.map` is a low finding, not a critical one.
- Storage keys, and what is cached there.

## Browser storage

- Which keys hold personal data, responses or preferences.
- Size, expiry and whether sign-out clears them.
- Anything that survives a reload that a shared device should not show.

## API surface

Build a table of method, path, auth required, parameters, and owner check. Then per endpoint:

| Probe | Pass | Finding |
|---|---|---|
| No session | `401` | data or a useful error |
| Valid session | own data only | other people's data |
| Made-up id | `403` or `404` | `200` |
| Id from the body while the path says another | body ignored | body trusted |
| Bulk and batch routes | each item validated | one item skips the check |
| Method override or alternate verb | refused | state change through a read route |
| Error bodies | one short message | stack, SQL, internal rule text |

Also record rate limits per route (`x-ratelimit-*`) and whether they are per address, per account or
per resource.

## Back end as a service

For Supabase, Firebase or Appwrite, using only the public key:

- API root asks for a secret key: pass.
- Schema listing or error hints that name real tables: low finding.
- A table read that returns rows: high or critical, stop and report.
- Open storage bucket: high.
- Exposed RPC or function that mutates data: high.

Use `limit=0` plus a count header so no other person's row is returned.

## AI features

- Can text in a user-controlled field change the assistant's instructions?
- Does the assistant have tools that reach beyond the current tenant?
- Are retrieved documents scoped to the current user?
- Is model output rendered as HTML?
- Is the model provider key held server side only?

## Depth pass, after an explicit yes

| Test | Needs | Bound |
|---|---|---|
| Tenant id swap | a second tenant owned by the user | read one row, then stop |
| Mass assignment | a scratch record | revert it |
| Open redirect | a callback route | one request |
| SSRF | a URL the server fetches | point at a controlled host only |
| Prompt injection | a scratch note | marker string, no real data |
| Share-code brute force | the code space and the limiter | estimate from the limiter, do not guess |
| Session fixation | sign-in twice | no other account |
