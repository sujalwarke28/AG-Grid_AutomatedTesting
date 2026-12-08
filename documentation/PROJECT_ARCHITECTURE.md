# Project architecture

## Directory layout

```
STQA_MajorProject/
├── config/                       Shared configuration, both targets
│   ├── local.properties
│   └── remote.properties
├── selenium/                     Module 1
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/aggrid/qa/
│       │   ├── configuration/    Configuration, BrowserFactory
│       │   ├── pages/            Page objects + GridLocators
│       │   │   └── components/   One class per grid area
│       │   └── utilities/        WaitUtility, GridValues, ScreenshotUtility
│       └── test/
│           ├── java/com/aggrid/qa/
│           │   ├── base/         BaseTest
│           │   ├── listeners/    Screenshot + summary listeners
│           │   └── tests/        Six test classes, 43 tests
│           └── resources/suites/ smoke.xml, regression.xml
├── cypress/                      Module 2
│   ├── cypress.config.js
│   ├── package.json
│   └── cypress/
│       ├── e2e/                  Six specs, 39 tests
│       └── support/              commands.js, selectors.js, values.js
├── jmeter/                       Module 3
│   ├── test-plans/ag-grid-api-load.jmx
│   ├── test-data/query-mix.csv
│   ├── summarise.py
│   └── README.md
├── jenkins/Jenkinsfile           Module 4
├── local-app/                    The local AG Grid harness (not the AUT)
│   ├── generate-dataset.py
│   ├── server.py
│   └── public/
├── scripts/                      One entry point per module, plus run-all
├── reports/                      Generated. Git-ignored.
└── documentation/                This folder
```

## The layering rule

Every module obeys the same three-layer separation:

```
   tests          what should be true        assertions live here, only here
     │
     ▼
 page objects     how to interact            no assertions, ever
     │
     ▼
  locators        where things are           no logic, only selectors
```

Two consequences, both of which were load-bearing during development:

- When AG Grid's DOM turned out to differ from expectation — which happened
  five separate times — only `GridLocators.java` or `selectors.js` changed. No
  test was edited.
- A page object that cannot assert cannot hide a failure. All 82 pass/fail
  decisions are in test files, where they are reviewable.

## How selectors were chosen

AG Grid's public demo offers no `data-testid`. Three kinds of selector were
available, and the policy is strictly ordered:

1. **ARIA attributes first.** `aria-sort`, `aria-rowcount`, `aria-selected`,
   `role="grid"`. These are part of AG Grid's accessibility contract, so they
   are stable across versions and describe *state* rather than appearance.
2. **AG Grid's documented structural classes second.** `ag-header-cell`,
   `ag-row[row-index]`, `ag-cell[col-id]`, `ag-paging-panel`. Documented, and
   the identifiers (`col-id`, `row-index`) are the ones the user's own data
   defines.
3. **Nothing else.** No generated ids, no nth-child chains, no XPath by text.

Where this was tested in anger: `div.ag-header-cell[col-id]` looked correct and
was wrong, because AG Grid's floating-filter row also carries
`ag-header-cell[col-id]`. The fix is in one place:

```java
public static final By HEADER_CELLS =
    By.cssSelector("div.ag-header-cell[col-id]:not(.ag-floating-filter)");
```

The same defect existed in the Cypress selectors and was fixed the same way.
Finding it in one module and immediately checking the other is the practical
benefit of keeping selectors centralised in both.

## Synchronisation: the central design decision

**No `Thread.sleep()` appears anywhere in this project.** Not in a utility, not
in a test, not commented out. Every wait is explicit and conditional.

The naive approach is to wait for the grid to *stop changing*. That is what the
first version of `WaitUtility.settled()` did: read the grid twice, and if both
reads agree, consider it settled. It was wrong, and it was wrong in the worst
possible way — intermittently.

AG Grid's quick filter debounces input by about 500 ms. Two back-to-back reads
complete in a few milliseconds, well inside that window, so both see the
pre-filter data, agree with each other, and the test proceeds to assert against
stale rows. It passed on a fast machine and failed on a loaded one.

The fix has two parts.

**Part one — require stability across poll intervals, not within a tick:**

```java
private static final int DEFAULT_STABLE_READS = 3;

public <T> T settled(Function<WebDriver, T> reader, String description,
                     int requiredStableReads) {
    // three consecutive equal reads, each from a separate 250 ms poll
}
```

Three reads spaced by the poll interval span 500 ms, so the debounce cannot
hide inside them.

**Part two, and the more important one — prefer waiting on an observable change
over waiting on stability.** Stability is an absence of evidence. A change is
evidence. Where the grid publishes its row count, the Cypress commands wait for
that count to *differ* from what it was before the action:

```javascript
cy.get(gridRoot).should('not.have.attr', 'aria-rowcount', countBefore);
```

That is deterministic: it cannot pass before the filter has taken effect,
however slow the machine. The equivalent Selenium path reads `aria-rowcount`
through `GridBodyComponent.reportedDataRowCount()`.

This distinction — waiting for a change rather than for quiet — is the single
most useful thing the project taught, and it is why the suites are stable
across both targets.

## Reading virtualised data

AG Grid keeps only a screenful of rows in the DOM. Asserting that a 1,000-row
sort is correct therefore means scrolling:

```java
public List<String> collectColumnValues(String colId, int maxRows)
```

It reads the rendered rows, keys each value by its `row-index` attribute,
scrolls the viewport, and repeats until it stops seeing new indices or hits
`maxRows`. Keying by `row-index` rather than appending is what makes it correct:
consecutive scroll positions overlap, and without the key the overlapping rows
would appear twice and corrupt the ordering check.

`GridValues.firstOrderingBreach()` then reports *where* an order broke:

```
position 7: 'Mexico' then 'Brazil' breaks ascending order
```

rather than returning a boolean. A boolean tells you a test failed; this tells
you what the grid did.

## Honest handling of absent features

Because the public demo lacks pagination and column filters, every such feature
is declared in configuration:

```properties
# config/remote.properties
feature.pagination=false
feature.columnfilter=false
feature.quickfilter=true
```

and every test that needs one declares its dependency:

```java
protected void requireFeature(String feature) {
    if (!configuration.supports(feature)) {
        throw new SkipException("NOT VERIFIED on target '" + configuration.targetName()
            + "': this target does not provide the '" + feature + "' feature. "
            + "Run with -Dtarget=local to verify it.");
    }
}
```

A `SkipException` is reported by TestNG as **skipped**, with that message. It
is not a pass. The Cypress equivalent is `this.skip()` driven by the same flags
in `cypress.config.js`.

This is the mechanism that keeps the remote run's "30 passed, 13 skipped"
truthful. Deleting those 13 tests, or passing them with a no-op assertion,
would both have produced a prettier number and a dishonest one.

## Configuration resolution

`Configuration.java` resolves each key in a fixed order:

1. A JVM system property — `-Dwait.explicit.timeout=40`
2. The properties file for the active target — `config/<target>.properties`
3. If neither has it, **throw**

There is no silent default. A missing key is a configuration error, surfaced
immediately with the key's name, rather than a mysterious timeout later.

Two practical details in that class. It walks up to four parent directories
looking for `config/`, so the suite runs identically from the project root,
from `selenium/`, or from a Jenkins workspace. And it guards against Surefire
passing the literal string `"${target}"` when the property is undefined, which
is a real Maven behaviour and produced a genuinely baffling failure before it
was handled.

## Module independence

Each module can be run alone, and each has a single entry point:

| Script | Runs | Exit code |
|--------|------|-----------|
| `scripts/run-selenium.sh` | Maven + TestNG | Maven's |
| `scripts/run-cypress.sh` | Cypress CLI | Cypress's |
| `scripts/run-jmeter.sh` | JMeter + summariser | non-zero if any scenario errored |
| `scripts/run-all.sh` | all three, in order | non-zero if any failed |

`run-all.sh` runs every module even when an earlier one fails, then prints a
combined verdict. A Cypress failure must not hide a JMeter failure — you want
both findings from one run, which is also why the Jenkins pipeline marks the
build `UNSTABLE` per stage rather than aborting.

Shared shell logic lives in `scripts/lib-common.sh`: `setup_java` pins JDK 21
for the current process only and explicitly does not modify `~/.zshrc`;
`start_harness`/`stop_harness` track the PID they started and kill only that.
