# Project overview

## Title

Design and Development of an Automated Software Testing and Quality Analysis
Framework for AG Grid using Selenium, Cypress, JMeter and Jenkins.

## What this project is

A testing framework. Not an application.

The thing being tested — the **application under test**, or AUT — is
[AG Grid](https://www.ag-grid.com/example/), a widely used JavaScript data grid
component. This project does not build AG Grid, own it, modify it or deploy it.
It builds the apparatus that examines it: four modules that drive it, measure
it, and report on what they found.

That distinction matters for the viva. A reasonable question is "what did you
build?" The answer is: a framework of 82 automated checks across two browser
automation tools, a parameterised load test, and a pipeline that runs all of it
from one button.

## Why AG Grid

A data grid is an unusually good subject for a testing project because its
behaviour is rich but precisely specifiable. Sorting either produces ordered
output or it does not. A filter either removes the non-matching rows or it does
not. Each of those is a real assertion with a real answer, so the test suite is
made of meaningful checks rather than padding.

AG Grid also presents three genuine automation difficulties, each of which the
framework had to solve rather than sidestep:

1. **Row virtualisation.** With 1,000 rows loaded, only about 17 to 28 exist in
   the DOM at any moment. A test that asserts "all 1,000 rows are sorted"
   cannot simply read the page; it has to scroll and accumulate.
2. **Asynchronous updates.** The quick filter debounces by roughly 500 ms.
   Reading the grid immediately after typing gives the *old* data, and a test
   that does so passes or fails depending on machine load.
3. **No stable test hooks.** AG Grid's public demo has no `data-testid`
   attributes. Selectors have to be built from the ARIA contract and AG Grid's
   documented class names.

Each of these is addressed in [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md).

## The four modules

| Module | Tool | What it answers |
|--------|------|-----------------|
| 1 | Selenium WebDriver + TestNG | Does the grid behave correctly when driven from outside the browser? |
| 2 | Cypress | Does it behave correctly when observed from inside the page, including when its data source misbehaves? |
| 3 | Apache JMeter | How does the HTTP layer underneath the grid respond under load? |
| 4 | Jenkins | Can all of the above be run, repeated and reported on by someone who did not write it? |

Modules 1 and 2 overlap deliberately but are not duplicates. Cypress adds
network-level coverage — stubbing the data request to return an empty set or a
500 error — that Selenium cannot reach. Where they do cover the same feature,
they do so through a different mechanism, which is how a disagreement between
them becomes informative rather than redundant.

## The two-target design

The public AG Grid demo does **not** enable every feature. Verified by
inspecting the live page:

| Feature | Public demo | Local harness |
|---------|-------------|---------------|
| Quick filter | yes | yes |
| Sorting | yes | yes |
| Row selection | yes | yes |
| Pagination | **no** | yes |
| Column filters | **no** | yes |
| Floating filters | **no** | yes |
| Side bar | yes | no |

The project therefore runs the same test code against two targets:

- `remote` — the real public demo at `https://www.ag-grid.com/example/`
- `local` — a small self-hosted harness in `local-app/` running the same
  AG Grid version (36.3.0) with the remaining features switched on

Tests for a feature the current target does not offer are **skipped with a
reason**, never reported as passed and never quietly dropped. Running against
`remote` yields 30 passed and 13 skipped; the skip message names the missing
feature and tells you to re-run with `-Dtarget=local`.

This is the project's main design decision, and it exists because the
alternative was worse. Testing only the public demo would leave pagination and
column filtering unverified. Testing only a local harness would mean never
touching the real AUT. Doing both, from one codebase, with honest skips, keeps
coverage and honesty at the same time.

## Verified results

Measured on an Apple M2, Chrome headless. These are run outputs, not estimates.

| Suite | Target | Passed | Failed | Skipped | Duration |
|-------|--------|-------:|-------:|--------:|---------:|
| Selenium | remote | 30 | 0 | 13 | 3 min 9 s |
| Selenium | local | 43 | 0 | 0 | 1 min 48 s |
| Cypress | remote | 24 | 0 | 15 | 1 min 28 s |
| Cypress | local | 38 | 0 | 1 | 10 s |

JMeter against the local harness, all four scenarios at 0.00% errors:

| Scenario | Threads | Samples | Mean | p95 | Req/s |
|----------|--------:|--------:|-----:|----:|------:|
| baseline | 1 | 60 | 3.1 ms | 5 ms | 2.0 |
| low | 5 | 430 | 2.2 ms | 5 ms | 9.7 |
| moderate | 20 | 2,210 | 5.2 ms | 12 ms | 37.1 |
| concurrent | 50 | 4,035 | 2.7 ms | 6 ms | 89.7 |

Those latencies describe a single-process Python server on one laptop. They are
**not** AG Grid's production performance, and nothing in this project claims
otherwise. See [JMETER_IMPLEMENTATION.md](JMETER_IMPLEMENTATION.md).

## What is explicitly out of scope

Per the project specification: no React, no MongoDB, no Spring Boot, no
authentication system, no cloud deployment, no Docker or Kubernetes, and no
separate web dashboard. Reports are produced by the tools themselves — TestNG
HTML, Cypress JUnit XML, the JMeter HTML dashboard — and surfaced through
Jenkins. Building a bespoke dashboard on top of them would have added a second
application to maintain and tested nothing.

## Where to go next

| You want to | Read |
|-------------|------|
| Install and run it | [SETUP_AND_CONFIGURATION.md](SETUP_AND_CONFIGURATION.md) |
| Understand the design | [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md) |
| See the strategy | [TEST_PLAN.md](TEST_PLAN.md) |
| See every test | [TEST_CASES.md](TEST_CASES.md) |
| Fix something broken | [TROUBLESHOOTING.md](TROUBLESHOOTING.md) |
| Prepare for the viva | [VIVA_PREPARATION.md](VIVA_PREPARATION.md) |
