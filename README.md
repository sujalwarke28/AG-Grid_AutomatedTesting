# AG Grid — Automated Software Testing and Quality Analysis Framework

An independent automated testing framework that evaluates the
[AG Grid](https://www.ag-grid.com/example/) data grid for functionality,
reliability and performance, using Selenium WebDriver, Cypress, Apache JMeter
and Jenkins.

Software Testing and Quality Assurance major project.

---

## What this is

AG Grid is the **application under test**. This repository holds the tests, not
the application: we do not own AG Grid's source or its deployment, so Jenkins
here orchestrates *our* suites rather than building *their* product.

| Module | Technology | Tests | What it covers |
|--------|-----------|-------|----------------|
| Selenium | Java 21, Selenium 4, TestNG, Maven, Page Object Model | 43 | Sorting, filtering, pagination, selection, data integrity, column operations |
| Cypress | JavaScript, Cypress 16 | 39 | The same behaviour from inside the page, plus network interception the Selenium suite cannot do |
| JMeter | Apache JMeter 5.6 | 4 scenarios | HTTP response time and throughput under controlled load |
| Jenkins | Declarative pipeline | 6 stages | Parameterised execution of all of the above |

## Two targets

Every browser suite runs against either target, selected by configuration. The
same page objects drive both, because both run AG Grid **36.3.0** and therefore
emit the same DOM.

| Target | What it is | Why it exists |
|--------|-----------|---------------|
| `remote` | `https://www.ag-grid.com/example/` | The real application under test. Results describe genuine AG Grid behaviour. |
| `local` | `local-app/`, the AG Grid Community library with a fixed 1000-row dataset | Deterministic, works offline, and exposes the features the public demo switches off. |

The local harness is not a convenience. DOM inspection on 2026-12-08 found that
the public demo **disables pagination** — it renders the pagination panel with
AG Grid's `ag-hidden` class and a row summary reading "0 to 0 of 0", presenting
1000 rows through virtual scrolling instead. It also provides no per-column
filters. Those features still have to be tested, so the harness provides a
target where they are switched on, and the suites report SKIPPED with a reason
on the target that lacks them.

## Current results

Every figure below came from a real run on 2026-12-08. Nothing here is
estimated.

| Suite | Target | Passed | Failed | Skipped | Duration |
|-------|--------|--------|--------|---------|----------|
| Selenium | `remote` | 30 | 0 | 13 | 3 min 9 s |
| Selenium | `local` | 43 | 0 | 0 | 1 min 48 s |
| Cypress | `remote` | 24 | 0 | 15 | 1 min 28 s |
| Cypress | `local` | 38 | 0 | 1 | 10 s |

JMeter, against the local endpoint, 0% errors in all four scenarios:

| Scenario | Threads | Samples | Mean | p95 | Req/s |
|----------|---------|---------|------|-----|-------|
| baseline | 1 | 60 | 3.1 ms | 5 ms | 2.0 |
| low | 5 | 430 | 2.2 ms | 5 ms | 9.7 |
| moderate | 20 | 2210 | 5.2 ms | 12 ms | 37.1 |
| concurrent | 50 | 4035 | 2.7 ms | 6 ms | 89.7 |

Every skip carries its reason in the report. A skip means "not verified on this
target", never a silent pass.

Jenkins ran all of the above as one pipeline on 2026-12-09:

| Build | Mode | Result | Duration |
|-------|------|--------|----------|
| #1 | `RUN_ALL` | FAILURE — report-path defect, fixed | 3 min 43 s |
| #2 | `RUN_ALL` | **SUCCESS** — 6 of 6 stages, 82 tests published | ~7 min |

Build #1's failure was a genuine CI configuration defect found by running the
pipeline, not by reading it. It is written up in
[documentation/JENKINS_IMPLEMENTATION.md](documentation/JENKINS_IMPLEMENTATION.md).

## Quick start

```bash
# Everything
./scripts/run-all.sh

# One module at a time
./scripts/run-selenium.sh --target remote --suite regression
./scripts/run-cypress.sh  --target local
./scripts/run-jmeter.sh
```

First run only: `cd cypress && npm install`.

Full, step-by-step setup for a fresh Apple Silicon Mac is in
[documentation/SETUP_AND_CONFIGURATION.md](documentation/SETUP_AND_CONFIGURATION.md).

## Layout

```
├── selenium/        Java/TestNG suite, Page Object Model
├── cypress/         Cypress specs and custom commands
├── jmeter/          Test plan, test data, raw .jtl results, summariser
├── local-app/       The local AG Grid harness and its HTTP server
├── jenkins/         The declarative pipeline
├── scripts/         run-selenium.sh, run-cypress.sh, run-jmeter.sh, run-all.sh
├── config/          remote.properties, local.properties
├── reports/         Generated output (not source)
└── documentation/   Full project documentation
```

## Documentation

| Document | Read it for |
|----------|-------------|
| [PROJECT_OVERVIEW.md](documentation/PROJECT_OVERVIEW.md) | Scope, objectives, what was delivered |
| [SETUP_AND_CONFIGURATION.md](documentation/SETUP_AND_CONFIGURATION.md) | Installing everything from scratch |
| [SYSTEM_REQUIREMENTS.md](documentation/SYSTEM_REQUIREMENTS.md) | Versions and hardware |
| [PROJECT_ARCHITECTURE.md](documentation/PROJECT_ARCHITECTURE.md) | How the pieces fit and why |
| [TEST_PLAN.md](documentation/TEST_PLAN.md) | Strategy, scope, coverage, exclusions |
| [TEST_CASES.md](documentation/TEST_CASES.md) | Every test case and its result |
| [SELENIUM_IMPLEMENTATION.md](documentation/SELENIUM_IMPLEMENTATION.md) | The Java suite in detail |
| [CYPRESS_IMPLEMENTATION.md](documentation/CYPRESS_IMPLEMENTATION.md) | The Cypress suite in detail |
| [JMETER_IMPLEMENTATION.md](documentation/JMETER_IMPLEMENTATION.md) | Performance method and limits |
| [JENKINS_IMPLEMENTATION.md](documentation/JENKINS_IMPLEMENTATION.md) | Pipeline and macOS specifics |
| [TROUBLESHOOTING.md](documentation/TROUBLESHOOTING.md) | Problems hit during development and their fixes |
| [VIVA_PREPARATION.md](documentation/VIVA_PREPARATION.md) | Demonstration script and likely questions |
| [FUTURE_SCOPE.md](documentation/FUTURE_SCOPE.md) | What a next iteration would add |
