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

## Property-test candidates

A second verdict, separate from the category. A property test states a rule that must hold for every input of a kind, lets a library generate many inputs (including the edges people forget: zero, empty, negative, very large, month end, odd text), and shrinks a failure to the smallest input that breaks the rule. For code with a large input space it guards more than a list of examples, with fewer tests. It does not make example tests obsolete in general: it is a different tool, and it is better only for a particular kind of code.

The category says whether a test is good; this verdict says whether a group of tests would be better as a property. A GOOD test can still be a candidate, and so can a WEAK or DUPLICATE one (converting it is then its fix).

### When a group of tests is a candidate

All three hold:

1. The code under test is deterministic given its inputs: a pure function, or one whose clock, ids and outside calls are injected. Typical areas: calculation, money and date arithmetic, parsing, formatting, validation, sorting and ranking, state transitions, serialisation, permission matrices.
2. Several tests (usually three or more) exercise the same function with different inputs and the same kind of check: a list of prices, a table of dates, an `it.each` or `[Theory]` table, a loop over cases, or a run of near-identical `it` blocks.
3. A rule can be written that holds for every valid input, in one of these shapes:

| Shape | Rule | Example |
|---|---|---|
| Invariant | every output satisfies a condition | a discounted price is between 0 and the full price |
| Round trip | decoding what was encoded gives back the input | `parse(format(d))` equals `d` |
| Oracle | the result equals a simpler, obviously correct version | the optimised ranking equals a plain sort by points, then wins, then name |
| Metamorphic | changing the input in a known way changes the output in a known way | adding a child never lowers a family plan's price; shuffling the entrants does not change the ranking |
| Idempotence | doing it twice equals doing it once | normalising a phone number twice |
| Model-based | random sequences of commands against the real code and a simple model end in the same state | booking and cancelling slots against an in-memory set of taken slots |
| Error contract | every input of an invalid class is refused the same way | any end date before the start date is rejected with the same error |

### When it is not a candidate

- The test checks one requirement with one literal answer and no rule generalises it ("the Gold plan costs £40"). Keep it as an example.
- What matters is a call to an outside system, a rendered screen, wording, or wiring between components. Most UI, route and handler tests are here.
- The only rule you can write repeats the implementation (`expect(f(x)).toBe(sameFormula(x))`). That oracle moves with the bug, so it is WEAK, for the same reason as an expected value computed by the code under test.
- The only rule is "does not throw" or "returns something". That is WEAK too, unless crashing on odd input is the real risk (a parser or validator fed by users).
- The input space is tiny (a boolean, an enum with three members). Test every value as examples.
- Building valid input needs so much setup that the generator becomes a second implementation.

### Properties with nothing to replace

Rule 2 above looks for groups of existing examples, but the strongest case for a property is often logic with few tests or none: a pricing, date or permission rule that matters and is barely tested. When rules 1 and 3 hold for such code, propose the property anyway, with `pbt_replace` 0 and `pbt_props` above 0, and list it among the gaps. Its value is the edges it will try, not the tests it removes.

### When the examples a property covers may be removed

A property replaces example tests only when all six hold; otherwise it is added beside them and nothing is removed.

1. **Anchor examples stay.** Keep two or three examples per rule, with literal expected values taken from the requirement. An invariant such as "never negative" still passes for a formula that is wrong for every input; the anchors catch that. Keep every example that pins a past bug (by ticket or commit), either as an example test or as an input the property always tries (fast-check `examples`, Hypothesis `@example`).
2. **The property implies each removed example.** The example's input is one the generator can produce, and the property's check fails on the wrong result the example catches. Name the boundaries the generator must reach (zero, empty list, month end, the largest amount) and check that it reaches them: a generator for 1 to 100 never tries 0.
3. **Proof by mutation, not by argument.** Run mutation testing on the code under test with the old tests, then with the property plus anchors. The new suite must kill at least as many mutants, and every mutant the old suite killed. Where the stack has no usable mutation tool, break the code by hand in five to ten ways (off by one, wrong boundary operator, dropped branch, swapped arguments, wrong rounding) and show each one fails the new suite. Record the scores in the clean-up plan. Mutation runs are heavy: limit each run to the files under test (StrykerJS `--mutate <file>`, Stryker.NET `--mutate`, mutmut `--paths-to-mutate`), and ask the owner before a run on their own machine that would load it for long.
4. **It is reproducible.** On CI the property runs with a fixed seed (or derandomised) and a bounded number of runs, and a failure prints the seed and the shrunk input. A property that picks a new seed on every CI run is FLAKY_RISK under the rule above: it can turn a build red with no code change.
5. **Something still explores.** A fixed seed means CI tries the same inputs on every run, so on CI the property is a large fixed table of examples. New edges are found only by a run with varying seeds: a scheduled CI job, or local runs left random. At least one must exist and be named in the clean-up plan, and each failure it finds becomes a fixed example. Without one, most of the property's value is gone.
6. **It stays fast.** Keep the run count and generator sizes so the property costs about what the examples it replaces cost; a slow property is a raised timeout by another name.

The audit names candidates and estimates how many examples each would replace. It never claims the guard is proven: that happens in the clean-up, through point 3.

### Existing property tests

Judge them with the same two edits, plus:

- The property re-implements the code, or only checks "no throw": WEAK.
- The generator cannot reach the boundaries that matter: WEAK.
- A filter or precondition (`fc.pre`, `assume`) discards most inputs, so few cases really run: WEAK.
- No fixed seed on CI: FLAKY_RISK. Check the shared test setup and runner config before judging a file: the seed is often set once for the whole suite (fast-check `configureGlobal`, a Hypothesis settings profile, an FsCheck config), not in each test.
- A fixed seed with a low run count, and no explicit examples for the boundaries: WEAK. The same few inputs run forever, so the edges must come from explicit examples (fast-check `examples`, Hypothesis `@example`) or a generator biased towards them.
- Report whether any job runs the properties with varying seeds (point 5 above); if none does, say so once per repo rather than per test.

### Libraries

Check that a library is maintained and fits the project's runner before proposing it; adding a dependency belongs to the clean-up plan, not the audit.

| Stack | Property tests | Mutation testing |
|---|---|---|
| JS/TS | fast-check | StrykerJS |
| C# | FsCheck, CsCheck | Stryker.NET |
| Python | Hypothesis | mutmut, cosmic-ray |
| Dart/Flutter | glados | mutation_test |
| Go | rapid, gopter (`testing/quick` is frozen) | gremlins, go-mutesting |
| Java/Kotlin | jqwik, Kotest property testing | PIT |
| Ruby | rantly, pbt | mutant |
| PHP | Eris | Infection |
| Swift | SwiftCheck | Muter |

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
