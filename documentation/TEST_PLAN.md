# Test plan

## 1. Purpose

To verify that AG Grid's core data-grid behaviour — rendering, sorting,
filtering, pagination, row selection and data integrity — is correct and
repeatable, and to characterise the HTTP layer beneath it under controlled
load.

## 2. Scope

### In scope

| Area | Covered by |
|------|------------|
| Grid structure and ARIA contract | Selenium, Cypress |
| Row virtualisation behaviour | Selenium, Cypress |
| Sorting: text, numeric, state cycling, persistence across scroll | Selenium, Cypress |
| Filtering: quick filter, column text filter, numeric range, combined | Selenium, Cypress |
| Pagination: navigation, page size, counts | Selenium, Cypress |
| Row selection: single, multiple, deselect, header checkbox, scroll | Selenium, Cypress |
| Data integrity: counts agree, cells non-empty, numerics parse | Selenium, Cypress |
| Data-contract and failure handling | Cypress only (`cy.intercept`) |
| Column operations: sortability, resize | Selenium only |
| HTTP response time and throughput | JMeter |
| Repeatable orchestration and reporting | Jenkins |

### Out of scope, and why

| Not tested | Reason |
|------------|--------|
| AG Grid Enterprise features | Not present in the free Community build used by both targets |
| Cross-browser (Firefox, Safari) | Specification fixes Chrome; adding drivers adds no new findings about the grid |
| Mobile and responsive layout | No stated requirement; AG Grid's own concern |
| Visual regression | Needs a baseline image store, out of proportion to the marks |
| Load against `ag-grid.com` | **Prohibited.** Generating traffic against a third party's public site is not ours to do |
| Browser-side render performance | Not measured; JMeter measures HTTP only, and the distinction is stated wherever numbers appear |

## 3. Test approach

**Black box, behaviour-driven.** AG Grid's source is not read to design tests.
Each test states a property a user could observe and checks it.

**Assertion-per-intent.** One test, one property. `sortTextColumnAscending...`
asserts ordering, not ordering *and* row count *and* header state. A failure
then names a single cause.

**Two independent implementations.** Selenium drives the browser from outside
via WebDriver; Cypress runs inside the page's event loop. Where both cover a
feature they do so by different means, so agreement is corroboration and
disagreement is a finding. Cypress additionally stubs the network, which
Selenium cannot.

**Honest skipping.** A feature the target does not provide yields a skip with a
named reason, never a pass. See
[PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md).

## 4. Test environment

| | |
|---|---|
| Hardware | MacBook Air M2, ARM64 |
| Browser | Chrome, headless by default, headed on demand |
| Targets | `remote` (ag-grid.com/example) and `local` (`local-app/`, AG Grid 36.3.0, 1,000 rows, seed 20251208) |
| Data | Deterministic. `generate-dataset.py` uses a fixed seed, so every run sees identical rows |

The fixed seed matters: without it, a sort test's result would depend on
randomly generated data and a failure could not be reproduced.

## 5. Entry criteria

- Java 21, Maven, Node, Cypress, JMeter installed and verified
- Chrome installed; Selenium Manager able to reach the network once
- For `local`: harness serves `http://localhost:8000/index.html`
- For `remote`: `https://www.ag-grid.com/example/` reachable
- `./scripts/run-selenium.sh --target local --suite smoke` reports 5 passed

## 6. Exit criteria

- All non-skipped tests pass on both targets
- Every skip carries a reason naming the missing feature
- JMeter reports 0% errors in all four scenarios
- Each module's report is produced and archived
- Jenkins can run any subset through parameters

Status against these criteria: all met except Jenkins **build execution**, which
is **NOT VERIFIED** — see [JENKINS_IMPLEMENTATION.md](JENKINS_IMPLEMENTATION.md).

## 7. Test levels and types

| Level | Applied as |
|-------|-----------|
| Component | AG Grid is itself a component; all functional tests sit here |
| Integration | Cypress data-contract specs: grid against its data source |
| System | `run-all.sh` and the Jenkins pipeline end to end |
| Regression | `regression.xml`, the full 43-test Selenium suite |
| Smoke | `smoke.xml`, 5 tests, ~15 s, used as the environment gate |
| Performance | JMeter, four scenarios |

## 8. Risks

| Risk | Impact | Mitigation | Status |
|------|--------|-----------|--------|
| AG Grid changes its DOM | Selectors break | Selectors centralised in two files; ARIA-first | Mitigated |
| Public demo changes its feature set | Tests silently cover less | Feature flags; skips are visible and counted | Mitigated |
| Async timing causes flakiness | Results untrustworthy | Wait on observable change, not stability; no sleeps | Mitigated |
| Network failure mid-run against `remote` | False failures | `local` target gives a fully offline equivalent | Mitigated |
| Chrome auto-updates | Driver mismatch | Selenium Manager re-resolves automatically | Mitigated |
| Virtualisation hides rows | Partial assertions | Scroll-and-accumulate keyed by `row-index` | Mitigated |
| Load test harms a third party | Unacceptable | Load targets localhost only | Mitigated by design |
| Local load numbers misread as AG Grid's | Misleading conclusion | Caveat printed in the summary, the README and the JMeter docs | Mitigated |

## 9. Schedule actually followed

| Phase | Work |
|-------|------|
| 1 | Requirements analysis, AUT investigation, DOM contract established |
| 2 | Selenium framework: config, POM, waits, utilities |
| 3 | Selenium suites: 43 tests, both targets |
| 4 | Cypress: 39 tests, including network stubbing |
| 5 | Local harness and dataset |
| 6 | JMeter: plan, scenarios, summariser |
| 7 | Jenkins pipeline, cross-module validation |
| 8 | Documentation |

## 10. Deliverables

| Deliverable | Location |
|-------------|----------|
| Selenium framework and suites | `selenium/` |
| Cypress suites | `cypress/` |
| JMeter plan, data, summariser | `jmeter/` |
| Jenkins pipeline | `jenkins/Jenkinsfile` |
| Local harness | `local-app/` |
| Execution summary (txt + json) | `reports/selenium/` |
| TestNG HTML report, JUnit XML | `selenium/target/surefire-reports/` |
| Failure screenshots | `reports/selenium/screenshots/` |
| Cypress JUnit XML, screenshots | `reports/cypress/` |
| JMeter `.jtl`, HTML dashboards, summary | `reports/jmeter/`, `jmeter/results/` |
| Documentation, 13 files | `documentation/` |

## 11. Defect reporting

Any failure produces, without manual intervention:

1. The assertion message, naming the expected and actual values
2. A PNG screenshot at the moment of failure (`ScreenshotListener`)
3. An entry in `execution-summary.txt` with the reason and screenshot path
4. A JUnit XML `<failure>` element, which Jenkins turns into a trend

No exception is caught and discarded anywhere in the framework. Where a
diagnostic is useful it is attached to the thrown error rather than printed and
swallowed — which is how the "In range" / "Between" filter-operator mistake was
found: the error message listed the operators AG Grid actually offered.
