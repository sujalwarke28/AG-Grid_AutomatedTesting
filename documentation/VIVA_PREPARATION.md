# Viva preparation

## The 60-second answer

> I built an automated testing and quality analysis framework for AG Grid, a
> JavaScript data grid. It has four modules: 43 Selenium tests in Java with
> TestNG and the Page Object Model, 39 Cypress tests that add network-level
> coverage Selenium cannot reach, a parameterised JMeter plan with four load
> scenarios, and a Jenkins pipeline that runs any subset of them from one
> button. 82 automated checks in total. Because AG Grid's public demo disables
> pagination and column filters, the same test code runs against two targets —
> the live demo and a local harness with those features enabled — and tests for
> a feature the target lacks are skipped with a stated reason rather than
> passed.

## Demonstration order

Fastest first, so you are never waiting.

```bash
# 1. ~15 s, proves everything works
$ ./scripts/run-selenium.sh --target local --suite smoke

# 2. ~10 s, 38 tests -- the speed difference is itself a talking point
$ ./scripts/run-cypress.sh --target local

# 3. ~30 s
$ ./scripts/run-jmeter.sh baseline

# 4. ~3 min, the real public demo, 30 passed and 13 skipped
$ ./scripts/run-selenium.sh --target remote

# 5. Headed, if asked to see it
$ ./scripts/run-selenium.sh --target local --headed
```

Then Jenkins: **Build with Parameters** → `RUN_SELENIUM` + `smoke`, and point
out that Cypress and JMeter stages are **grey**, meaning skipped rather than
failed.

Have `reports/jmeter/performance-summary.txt` and
`reports/selenium/execution-summary.txt` already open in a second window.

## Questions you will probably be asked

### "Why both Selenium and Cypress? Isn't that duplication?"

No, and the sharpest evidence is `06-data-contract.cy.js`. Cypress runs inside
the page and can intercept the grid's own HTTP traffic, so it can stub the data
request to return an empty array or an HTTP 500 and check how the grid copes.
There is no sequence of clicks from outside the browser that makes a server
return 500 — Selenium cannot reach those states at all.

Where both suites do cover a feature, they reach it by different machinery, so
agreement is corroboration and a disagreement would be a real finding.

### "Why are 13 tests skipped? Did they fail?"

They did not run. AG Grid's public demo does not enable pagination or column
filters — verified by inspecting the live DOM. Those tests declare their
dependency, and when the target cannot satisfy it they raise a `SkipException`
with a message naming the missing feature and telling you to re-run with
`-Dtarget=local`. Against the local harness all 43 pass.

The alternative was deleting those tests or passing them with a no-op. Both
would have produced a nicer number and a dishonest one.

### "How do you handle AG Grid's virtual scrolling?"

Only 17 to 28 rows of 1,000 exist in the DOM at any moment. To assert that a
full sort is correct, `collectColumnValues` reads the rendered rows, keys each
value by its `row-index` attribute, scrolls the viewport and repeats until no
new indices appear.

Keying by `row-index` is the essential part: consecutive scroll positions
overlap, so appending blindly would duplicate rows and corrupt the ordering
check. And `DataValidationTest.gridVirtualisesItsRows` asserts that
virtualisation is actually happening — it checks the assumption the rest of the
suite depends on.

### "How do you avoid flaky tests? Do you use sleeps?"

No sleeps anywhere. Every wait is explicit and conditional.

The interesting part is that explicit waits alone were not enough. My first
`settled()` read the grid twice and treated agreement as settlement. AG Grid's
quick filter debounces by about 500 ms, so two reads a few milliseconds apart
both saw pre-filter data, agreed, and the test asserted against stale rows. It
passed on an idle machine and failed under load.

Two fixes. Three consecutive equal reads on separate 250 ms poll intervals, so
the debounce cannot hide between them. And more importantly, wherever the grid
publishes its state, wait for that state to **change** rather than to settle —
`aria-rowcount` must differ from its pre-filter value. A change is positive
evidence; stability is only the absence of evidence.

### "What was the hardest bug?"

JMeter collecting zero samples while reporting success. No error, exit code 0,
an empty results file. I found and fixed two plausible causes — a mis-encoded
loop controller and a CSV path resolved against the wrong directory — and it
still collected nothing. I then bisected the `.jmx`, removing one element at a
time, and found a ConstantThroughputTimer set to `0`. Zero requests per minute:
JMeter waited out the full duration, sent nothing, and exited cleanly.

A tool that reports success while doing nothing is worse than one that crashes,
and nothing but narrowing the configuration until the behaviour changed would
have found it.

### "Did you find any real defect?"

One, in the local harness server, and it is the right shape for a load-testing
finding. At 20 concurrent threads, a third of samples failed with
`SocketException: Connection reset`. The cause was two Python standard-library
defaults: `HTTPServer` listens with a backlog of **5**, so the kernel's accept
queue overflowed, and `BaseHTTPRequestHandler` speaks HTTP/1.0, so every
request opened a fresh TCP connection. Setting `request_queue_size = 128` and
`protocol_version = "HTTP/1.1"` took errors to 0.00%.

It was invisible at 1 and 5 threads. Only concurrency exposed it, which is the
entire argument for load testing.

I found no defect in AG Grid itself. Two failures that looked like AG Grid bugs
turned out to be mine — see the next question.

### "Were any of your failures your own fault?"

Several, and they are the most useful thing I learned. A failing test is a
claim about two things, the application and the test, and the test is the more
likely suspect.

- A numeric sort failed against the public demo. AG Grid renders negatives in
  accounting notation, `($2,947)`, and my parser read it as positive 2947. The
  grid was right.
- `div.ag-header-cell[col-id]` looked correct and also matched floating-filter
  cells, so header counts were double. Fixed with
  `:not(.ag-floating-filter)` — in both modules, because the same defect was
  latent in the Cypress selectors.
- A JMeter assertion checked `$.total == 1000`, but the sampler filters by
  country, so the total legitimately varies. 33% "errors" that were entirely my
  assumption.
- `ag-overlay-no-rows-center` does not exist in AG Grid 36. I found that by
  opening the failure screenshot and seeing the overlay render correctly.

### "How did you work out the selectors with no test ids?"

Evidence, not guessing. Headless Chrome with `--dump-dom`, a temporary
`DomProbe` TestNG class since deleted, and reading failure screenshots.

The policy is ARIA first — `aria-sort`, `aria-rowcount`, `aria-selected`,
`role="grid"` — because those are AG Grid's accessibility contract and describe
state rather than appearance. Then AG Grid's documented structural classes with
their `col-id` and `row-index` attributes. Never a generated id, an nth-child
chain, or XPath by text.

### "Why not load-test the real AG Grid site?"

Because it is not mine to load. Pointing 50 threads at a third party's public
website consumes their bandwidth without consent and is indistinguishable from
a small denial-of-service attempt. Load goes to a local harness instead.

The cost is that the latency figures describe a Python server on one laptop,
not AG Grid's production performance, and that caveat is printed in the summary
file, the README and the JMeter documentation. What the numbers are legitimately
for is comparison between the four scenarios on the same machine — which is how
the backlog defect was found.

### "Your 20-thread run is slower than your 50-thread run. Why?"

Because the scenarios are paced, not saturating — 120 requests per minute per
thread, so neither run comes near the server's capacity. At that load the
dominant variable is background activity on the laptop, not thread count, and
`moderate` also runs longest at 60 seconds.

The defensible conclusion is narrow: all four scenarios complete with no errors
and single-digit-millisecond latency, and the four runs are not separated enough
to establish a scaling curve. Establishing one would mean removing the pacing
and increasing load until errors appear, which would measure the Python
harness's capacity — a number of no interest, since the harness is scaffolding.

### "Does JMeter measure AG Grid's performance?"

No, and this distinction is stated everywhere the numbers appear. JMeter times
HTTP responses. It does not run a browser or execute JavaScript, so it cannot
measure how long AG Grid takes to sort 1,000 rows or rebuild its virtualised
row window — all of which happens after the response JMeter timed has arrived.

Browser-side render performance is explicitly not measured by this project. The
nearest figure available is a Selenium test's duration, and that is a test
duration, not a performance measurement.

### "Why did pagination state leak between tests?"

Because my reset was incomplete. `resetGridState()` cleared filters, sorts and
selection but did not return to page one, so a test that had navigated left the
grid on page 5 and a later test asserted against rows it never asked for.
`goToFirstPageIfNeeded()` is now in the reset path. Test isolation has to
include every piece of state the previous test could have touched, not just the
obvious ones.

### "Why does the Jenkins pipeline set PATH and JAVA_HOME explicitly?"

Jenkins installed via `brew services` runs as a macOS LaunchAgent, which does
not read your shell profile. Its `PATH` is roughly `/usr/bin:/bin`, so `mvn`,
`node` and `jmeter` are all not found, and `JAVA_HOME` is unset so Maven picks
the wrong Java. A pipeline that works perfectly from a terminal fails
immediately there.

`BROWSER_HEADLESS=true` is in the same block for a related reason: a
LaunchAgent has no window server session, so headed Chrome cannot start at all.

### "Why UNSTABLE instead of FAILURE?"

So one module's failure does not hide another's. Each suite runs with
`sh(returnStatus: true)` and calls `unstable()` on a non-zero exit, which
records the failure and lets the pipeline continue. You get all three findings
from one build. `UNSTABLE` is still not green, so nothing is concealed.

### "Did your Jenkins pipeline actually run?"

No, and I will not claim it did. The pipeline is written and its Groovy is
validated, but the job was never created and no build was executed, because
this Jenkins instance denies anonymous read access and the credentials are the
user's.

What I did verify is the part most likely to break: I ran all three modules
under `env -i` with nothing but the `PATH` and `JAVA_HOME` the pipeline sets,
reproducing Jenkins' restricted environment. Selenium smoke 5/5, Cypress 38
passed and 1 skipped, JMeter baseline 0% errors. So tool resolution, the Java
version and headless Chrome under a sessionless process all work. Jenkins'
own job loading and build orchestration are **NOT VERIFIED**, and the
documentation says so.

### "What would you do differently?"

Three things.

Start with the local harness rather than the public demo. Half the early
difficulty came from a target whose features I had not yet established, and the
dual-target design emerged as a response to that rather than as a plan.

Write the stability-versus-change wait correctly the first time. The debounce
bug was latent for a while and could have polluted results I had already
recorded.

Add browser-side performance measurement, via the Navigation Timing API from
inside Cypress. It is the gap in the current coverage, and JMeter cannot close
it.

## Numbers to have memorised

| | |
|---|---|
| Total automated checks | 82 |
| Selenium tests | 43, in 6 classes |
| Cypress tests | 39, in 6 specs |
| JMeter scenarios | 4 |
| Jenkins stages | 7 |
| Selenium, remote | 30 passed, 0 failed, 13 skipped, 3 min 9 s |
| Selenium, local | 43 passed, 0 failed, 0 skipped, 1 min 48 s |
| Cypress, local | 38 passed, 1 skipped, 10 s |
| Cypress, remote | 24 passed, 15 skipped, 1 min 28 s |
| JMeter | 0.00% errors in all four scenarios |
| Rows in the dataset | 1,000, fixed seed 20251208 |
| Rows in the DOM at once | 17–28 |
| AG Grid version, both targets | 36.3.0 |
| `Thread.sleep` calls | 0 |

## Things not to say

- Do not say the Jenkins pipeline has been demonstrated. It has not.
- Do not present the JMeter latencies as AG Grid's performance.
- Do not describe the local harness as the application under test. AG Grid is;
  the harness is a controlled environment for features the demo disables.
- Do not call the 13 skips failures, or imply they are passes.
- Do not claim a defect was found in AG Grid. One was found in the harness
  server; the rest were in my own code.
