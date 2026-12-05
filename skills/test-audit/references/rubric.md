# The rubric

What a unit test is for, in this audit: it runs on every CI build and every agent change, so each one must earn its run time. A good unit test tells an agent what the code promises, fails the moment that promise breaks, and stays quiet when someone refactors without changing behaviour. Anything else costs CI minutes and agent attention and protects nothing.

## The two edits

Judge every test against two imagined edits to the code under test:

1. **Break the behaviour.** Return a wrong value, skip a write, send the email twice, drop a validation. If the test still passes, it proves nothing.
2. **Change the internals, keep every result.** Rename a private helper, reorder internal calls, swap a loop for a query, restructure markup. If the test now fails, it is pinned to the implementation.

A good test catches edit 1 and survives edit 2.

Behaviour is what a caller can observe: return values, thrown error types that callers branch on, state they can read back, and what an outside system receives (a database write, an HTTP request to a payment provider, an email or queue payload, what a user sees on screen). A call to an internal helper is not behaviour.

## Categories

Give each test case exactly one category: the worst one that applies. The counts per file must add up to the file's test count.

| Category | Meaning | Usual action |
|---|---|---|
| GOOD | Passes both edits. Concrete input, expected value taken from the requirement, driven through the public interface. | Keep |
| WEAK | Still passes when behaviour breaks. | Rewrite the assertion, or delete |
| IMPL_PINNED | Fails on a harmless refactor. | Rewrite against observable output |
| UNNECESSARY | Protects nothing worth a CI run. | Delete |
| DUPLICATE | The same behaviour is already asserted elsewhere. | Delete or merge into the twin |
| FLAKY_RISK | Result can change without a code change. | Fix the cause (never just raise a timeout) |

Disabled, focused and todo tests are counted separately in `skipped` and still get one of the six categories.

### WEAK: passes when behaviour breaks

- Loose assertions: truthy, defined, not null, "was called" without arguments, length greater than zero.
- The expected value is computed by the code under test, or copied from its output.
- The assertion checks data the test built itself (the mock returns X, the component shows X, nothing in between was tested).
- No assertion at all, or the only assertion is "did not throw" where throwing was never likely.
- So much is mocked that the code under test barely runs.
- Snapshot or golden file that nobody reads when it changes.
- A "should not happen" check with no paired case where it does happen, so it passes even when the code under test never ran.

| Stack | Weak | Better |
|---|---|---|
| JS/TS | `expect(result).toBeTruthy()` | `expect(result).toEqual({ total: 1250, currency: 'GBP' })` |
| C# | `Assert.NotNull(invoice);` | `Assert.Equal(1250, invoice.TotalPence);` |
| Python | `assert response` | `assert response.status_code == 409` |
| Dart | `expect(find.byType(Text), findsWidgets)` | `expect(find.text('Court 2 booked'), findsOneWidget)` |

### IMPL_PINNED: fails on a harmless refactor

- Asserts calls, call order or call counts on internal helpers, repositories or hooks (a mock at an outside boundary is fine: what Stripe or the mailer receives is behaviour).
- Asserts the shape of an internal query (an aggregation pipeline, a SQL string, an ORM filter object) where the rows that come back are what matters. Better: real or in-memory data in, ids out.
- Asserts private state, private method names, CSS class names, DOM nesting or widget tree types that are not part of the requirement.
- Finds elements by structure (`querySelector('.mb-4')`, `nextElementSibling`, `children[1]`) where a role, label or visible text would do.
- **Reads application source as text** (`readFileSync('src/...')`, `File.ReadAllText("Service.cs")`) and searches it with a regex. That is a lint rule in the wrong place: it is slow, it misses aliasing, and it breaks on formatting. Mark it IMPL_PINNED with action MOVE when the rule it guards is real (security, architecture), so it becomes a lint or static check step; REMOVE when it is not.

### UNNECESSARY: protects nothing

- Asserts a constant equals itself, a config file restates its values, or an enum has the members it declares.
- Tests the framework or a library (that React renders, that `JSON.parse` parses, that the ORM saves).
- Tests a trivial getter, setter, passthrough or DTO with no logic.
- Pins wording that is not a requirement (copy that a designer will change) when a translation or catalogue check already covers it.
- Tests dead code that nothing calls.

### DUPLICATE

The same behaviour, same inputs class and same outcome is asserted by another test, in the same file or elsewhere. Name the twin in the note. Parameterised variations that cover different boundaries are not duplicates.

### FLAKY_RISK: result can change without a code change

| Cause | Fix |
|---|---|
| Reads the real clock (`Date.now`, `DateTime.Now`, `datetime.now`, `DateTime.now()`) | Inject a clock, or use fake timers set to a fixed instant |
| Dates near midnight, month end, DST, or a time zone assumption | Pin the time zone in the test runner; test the boundary on purpose |
| Real sleeps (`setTimeout`, `Thread.Sleep`, `Task.Delay`, `Future.delayed`, `time.sleep`) | Fake timers or an awaitable signal |
| "Wait 50 ms, then assert it is not shown" | Wait for a positive signal first, then assert the absence |
| Raised timeouts (5 s waits, 20 s test timeouts) | Find why it is slow (cold module load, real debounce, chained mocks) and fix that |
| Randomness without a seed, random ids in assertions | Seed it or assert the shape, not the value |
| Order of unordered results (hash maps, `Promise.all`, DB without sort) | Sort before comparing |
| Shared state between tests (module mocks, singletons, DI containers, static fields, query caches) not reset | Fresh instance per test; reset in teardown |
| Real network, database, file system or child process in a unit test | Fake the boundary, or move it to the integration suite |
| Missing `await` on an async assertion | Await it |

A test that failed and then passed with no change in the repeated runs is proven flaky: always list it, whatever its category.

## Actions per file

| Action | When |
|---|---|
| KEEP | Every test is GOOD, or the rest are trivial to leave |
| FIX | Some tests need a rewrite or a timing fix; the file stays |
| MERGE | The file overlaps another file; fold it into the twin |
| SPLIT | The file mixes unrelated behaviours or is too long to review |
| REMOVE | Nothing in it is worth keeping |
| MOVE | Its checks are real rules but belong in lint, a static check or the integration suite |

## Things to report beyond the categories

- Tests whose title or comment says "expected to fail" or "known bug" but now pass (stale label), and the reverse: known defects parked as `todo` or `skip` that can never fail CI.
- Test files that never run: outside the runner's include pattern, in a suite no pipeline or hook runs, or behind an opt-in flag nobody sets. Count them in `skipped`; a never-run test is UNNECESSARY with action REMOVE, or a rename so it runs if it is worth keeping.
- Tests that skip on CI (`runIf(!CI)`, a git-ignored sample file): count them in `skipped` and say where they do run.
- Test doubles that fail open: a fake HTTP layer that answers an unknown route with an empty success or a quiet 404 lets a test stub the wrong path and still pass, and lets "shows nothing about X" checks pass on a page that never loaded. The fake should fail the test on an unmatched call. Also check whether fake replies and request bodies are typed or validated by the schemas the real code uses; hand-written objects drift.
- An expected value built with the same helper the code under test uses (a date helper, a formatter) is WEAK even when the helper is shared: an off-by-one in it moves both sides. Freeze the clock and write the literal value.
- A monorepo package tested against another package's build output (`dist/`) rather than its source: a stale build fails or, worse, passes against old code.
- Suite-level setup that causes flakiness: global timeouts, mock reset settings that wipe mock implementations without warning, missing time zone, shared caches.
- Important behaviour with no test at all (payments, auth, webhooks, data writes), briefly. This is a gap list, not part of the counts.
