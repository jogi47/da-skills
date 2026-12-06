# Before and after

Each pair keeps every fact the code needs and drops the rest. When nothing useful is left, the
comment goes.

## Change narration and tickets (C1, C3)

Before:

```js
// ADO 28291 (2 Dec 2026): changed the timeout from 10 s to 25 s because jobs were cut off mid-run
const SHUTDOWN_TIMEOUT_MS = 25_000;
```

After:

```js
// Longest job (the nightly invoice run) takes about 20 s; it must finish before the process exits.
const SHUTDOWN_TIMEOUT_MS = 25_000;
```

The reason stays, written as a fact about the code. The ticket, the date and the old value go in the
commit message.

## A comment that only narrated (C1)

Before:

```dart
// Now uses the secure box instead of plain Hive
final token = await secureStorage.read(key: 'token');
```

After:

```dart
final token = await secureStorage.read(key: 'token');
```

The code already says it reads secure storage. If the reason matters ("Android backups copy the plain
Hive box, so the token must not live there"), write that instead.

## Restating (C7)

Before:

```python
# Save the booking
booking.save()
```

After:

```python
booking.save()
```

Before:

```ts
/**
 * Gets the club.
 * @param clubId the club id
 * @returns the club
 */
function getClub(clubId: string): Promise<Club>
```

After (in a repository that wants doc comments on exports):

```ts
/** Throws NotFound when the club is archived, even if the id exists. */
function getClub(clubId: string): Promise<Club>
```

## Rename instead of comment

Before:

```js
// minutes before the booking when the reminder goes out
const t = 120;
```

After:

```js
const REMINDER_LEAD_MINUTES = 120;
```

## Commented-out code and dividers (C5, C6)

Before:

```js
// ===================== HELPERS =====================

// const legacyTotal = items.reduce((a, b) => a + b.price, 0);
const total = sumPrices(items);
```

After:

```js
const total = sumPrices(items);
```

## Workaround that earns its comment

```ts
// Safari drops a SameSite=None cookie set from a redirect (https://bugs.webkit.org/show_bug.cgi?id=226440),
// so the login sets it on the page load after the redirect. Remove once Safari 18 is the oldest supported.
```

It names the cause, links the public upstream bug and says when it can go.

## Dates that are domain facts (C2, kept)

```py
# The UK tax year starts on 6 April, so April 1-5 belongs to the previous year.
```

The checker flags "6 April". The date is a rule of the domain, not history: keep it and say so in the
report.
