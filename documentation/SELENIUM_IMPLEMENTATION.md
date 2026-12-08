# Selenium implementation

Module 1. The largest module, 10 of the 20 marks, 43 tests.

## Running it

*Where:* project root.

```bash
# Full regression against the local harness
$ ./scripts/run-selenium.sh --target local

# Against the real public demo
$ ./scripts/run-selenium.sh --target remote

# Smoke only, ~15 s
$ ./scripts/run-selenium.sh --target local --suite smoke

# Watch it happen in a visible browser
$ ./scripts/run-selenium.sh --target local --headed
```

Or through Maven directly, from `selenium/`:

```bash
$ mvn test -Dtarget=local -Dsuite=src/test/resources/suites/regression.xml
$ mvn test -Dtarget=remote -Dbrowser.headless=false
```

The script is the better entry point: it pins JDK 21, starts and stops the
local harness, and passes the exit code through.

## Package structure

```
com.aggrid.qa
├── configuration
│   ├── Configuration.java      Property resolution, typed accessors
│   └── BrowserFactory.java     Chrome construction
├── pages
│   ├── GridLocators.java       Every selector, and nothing else
│   ├── BasePage.java           Interaction primitives
│   ├── AgGridPage.java         The grid page; composes the components
│   └── components
│       ├── GridHeaderComponent.java
│       ├── GridBodyComponent.java
│       ├── FilterComponent.java
│       ├── PaginationComponent.java
│       ├── SelectionComponent.java
│       └── SortState.java      enum: ASCENDING, DESCENDING, NONE
└── utilities
    ├── WaitUtility.java
    ├── GridValues.java
    └── ScreenshotUtility.java

test
├── base/BaseTest.java
├── listeners/ScreenshotListener.java
├── listeners/ExecutionSummaryListener.java
└── tests/  (six classes)
```

### Why components rather than one page class

`AgGridPage` would otherwise be a thousand-line class mixing header, body,
filter, pagination and selection concerns. Splitting by grid *area* means a
filter test touches `FilterComponent` only, and a change to AG Grid's filter
popup DOM cannot break a sorting test.

**Page objects never assert.** They return values and throw on structural
problems, such as a filter operator that does not exist. Every `assertThat` in
the module is in `src/test/java/.../tests/`.

## Configuration

`Configuration` is a singleton resolving each key in this order:

1. JVM system property (`-Dwait.explicit.timeout=40`)
2. `config/<target>.properties`
3. Throw, naming the missing key

Three implementation details that are not obvious:

**It searches upward for `config/`.** Up to four parent directories. This is
why the suite runs identically from the project root, from `selenium/`, and
from a Jenkins workspace whose layout differs.

**It guards against Surefire's literal `${target}`.** When a Maven property is
undefined, Surefire can pass the un-substituted string `"${target}"` into the
JVM. Without a guard, `Configuration` would look for
`config/${target}.properties` and report a confusing missing-file error. The
guard is four lines and saved a long diagnosis the second time it happened.

**There are no silent defaults.** A missing key fails immediately, by name,
rather than becoming a zero-millisecond timeout somewhere later.

Typed accessors keep the tests readable — `configuration.textColumn()`,
`numericColumn()`, `supports("pagination")` — so no test contains a raw
property string.

## BrowserFactory

Chrome only, as specified. Three deliberate choices:

```java
options.addArguments("--headless=new");      // the modern headless mode
options.addArguments("--window-size=1600,1000");
// no implicit wait is set, intentionally
```

- `--headless=new` rather than the legacy flag: the old mode renders
  differently enough to change what AG Grid virtualises.
- An explicit window size, because headless Chrome's default viewport is small
  and AG Grid renders fewer rows in a short window — which would silently
  change how many rows a test can read.
- **No implicit wait.** Mixing implicit and explicit waits in Selenium produces
  unpredictable compound timeouts; this is documented in a comment in the file
  so nobody adds one later thinking it was an omission.

Selenium Manager resolves the driver. No `WebDriverManager` dependency, no
committed binary, no driver path.

## WaitUtility, and the bug worth describing

Every wait is explicit. There is no `Thread.sleep` in the module.

The first version of `settled()` read the grid twice in a row and treated
agreement as settlement. AG Grid's quick filter debounces by about 500 ms, so
two reads a few milliseconds apart both saw pre-filter data, agreed, and the
test asserted against stale rows. It passed on an idle machine and failed under
load — the worst failure mode a test can have.

The corrected version requires three consecutive equal reads taken on separate
poll intervals:

```java
private static final int DEFAULT_STABLE_READS = 3;

public <T> T settled(Function<WebDriver, T> reader, String description,
                     int requiredStableReads) { ... }
```

At a 250 ms poll, three reads span 500 ms, so the debounce cannot hide between
them. The Javadoc records why the old version was unsound, because the code
looks more suspicious than the thing it replaced.

**The better lesson is in the layer above.** Where the grid publishes its state,
the page objects wait for that state to *change* rather than to settle:
`reportedDataRowCount()` reads `aria-rowcount`, and a filter wait blocks until
it differs from the pre-filter value. A changed value is positive evidence; a
stable value is only the absence of evidence.

## GridValues

Two functions earn their place.

**`parseNumber`** handles AG Grid's formatting, including accounting notation
for negatives:

```java
boolean negative = (trimmed.startsWith("(") && trimmed.endsWith(")"))
        || trimmed.startsWith("-") || trimmed.startsWith("−");
String digitsOnly = trimmed.replaceAll("[^0-9.]", "");
return negative ? -magnitude : magnitude;
```

`($2,947)` means −2947. Before this, a numeric ascending-sort test failed
against the public demo and looked like an AG Grid defect. It was not: the
parser was reading negatives as positive. The lesson that went into the viva
notes is that a failing test is a claim about two things — the application and
the test — and the test is the more likely suspect.

**`firstOrderingBreach`** returns a description rather than a boolean:

```
position 7: 'Mexico' then 'Brazil' breaks ascending order
```

A boolean says a test failed. This says what the grid did.

## Locators

All of them in `GridLocators.java`, ARIA-first. Representative entries:

```java
public static final By HEADER_CELLS =
    By.cssSelector("div.ag-header-cell[col-id]:not(.ag-floating-filter)");

public static By rowSelectionCheckbox(int rowIndex) {
    return By.cssSelector("div.ag-row[row-index='" + rowIndex + "'] "
        + "div.ag-selection-checkbox div.ag-checkbox-input-wrapper");
}

public static By floatingFilterInput(String columnId) {
    return By.cssSelector("div.ag-header-row-filter "
        + "div.ag-header-cell.ag-floating-filter[col-id='" + columnId + "'] "
        + "div.ag-floating-filter-input > div:not(.ag-hidden) "
        + "input.ag-input-field-input");
}
```

Each of those three encodes a defect found by running against the real DOM:

1. `[col-id]` alone also matches floating-filter cells, so a header count was
   double what it should have been.
2. AG Grid renders the selection `<input>` transparent and zero-area; Selenium
   correctly refuses to click an invisible element. The clickable thing is the
   wrapper `div`.
3. A numeric column renders **two** floating-filter inputs, one of them
   `ag-hidden` for the second bound of a range. Without
   `> div:not(.ag-hidden)`, the locator matched two elements and typing went to
   the wrong one.

None of these were guessed. They came from `--dump-dom`, from a temporary
`DomProbe` test class since deleted, and from reading failure screenshots.

## Clicking, three ways

```java
clickElement(By)        // scrollIntoView + native click -- the default
clickInPlace(By)        // native click, no scroll -- popup internals
clickWithJavascript(By) // reserved for pagination arrows
```

JavaScript `.click()` dispatches a synthetic event that AG Grid's pickers
ignore — the page-size dropdown and the filter-type selector simply do not
open. Native clicks are therefore the default. But `scrollIntoView` inside an
open filter popup can scroll the popup out from under the cursor, hence
`clickInPlace`. The JavaScript variant survives only for pagination arrows,
where it is reliable and the native path is fiddly.

Closing a filter popup needed its own fix. Sending ESCAPE to the popup `div`
raised `element not interactable` — the stack trace showed the key going to a
non-focusable container. The working form targets the active element:

```java
new Actions(driver).sendKeys(Keys.ESCAPE).perform();
```

Clearing a field likewise: `CMD+A` then type is unreliable in headless Chrome
on macOS, so `clearField` sends `END` followed by repeated `BACK_SPACE`.

## Reading virtualised rows

```java
public List<String> collectColumnValues(String colId, int maxRows)
```

Reads rendered rows, keys each value by its `row-index`, scrolls
`ag-body-vertical-scroll-viewport`, repeats until no new indices appear.
Keying is essential: successive scroll positions overlap, and appending blindly
would duplicate rows and break the ordering check.

`reportedDataRowCount()` reads `aria-rowcount` and subtracts the counted header
rows, because AG Grid includes header rows in that total.

## Test base class

```java
public abstract class BaseTest {
    protected WebDriver driver;
    protected Configuration configuration;
    protected WaitUtility waits;      // named 'waits', not 'wait'
    protected AgGridPage grid;
}
```

The field is `waits` because `wait` collides with `Object.wait()`, which is
`final` and cannot be shadowed by a method — a compile error that is baffling
for about ten minutes.

- Browser is created **per class**, not per method: AG Grid's demo takes
  several seconds to load, and 43 fresh browsers would triple the runtime for
  no isolation benefit.
- `resetGridState()` runs before **every** method: clears filters, clears
  sorts, clears selection, and returns to page one. The last of those was added
  after pagination state leaked between tests and made a later test fail on
  data it never asked for.

Feature gating:

```java
protected void requireFeature(String feature) {
    if (!configuration.supports(feature)) {
        throw new SkipException("NOT VERIFIED on target '"
            + configuration.targetName() + "': this target does not provide the '"
            + feature + "' feature. Run with -Dtarget=local to verify it.");
    }
}
```

TestNG reports this as **skipped**, with the message. It is not a pass.

## Reporting

| Output | Path |
|--------|------|
| Execution summary, human readable | `reports/selenium/execution-summary.txt` |
| The same, machine readable | `reports/selenium/execution-summary.json` |
| Failure screenshots | `reports/selenium/screenshots/` |
| TestNG HTML | `selenium/target/surefire-reports/` |
| JUnit XML, for Jenkins | `selenium/target/surefire-reports/*.xml` |

`ExecutionSummaryListener` writes totals, duration, per-test status with
timings, the failure reason, and the screenshot path. `ScreenshotListener`
captures a PNG on failure, named by class, method and timestamp.

Those screenshots are not decoration. The `ag-overlay-no-rows-center` selector
that does not exist in AG Grid 36 was found by opening a failure screenshot and
seeing the overlay rendering "No Rows To Show" correctly — the grid was right
and the selector was obsolete.

`testFailureIgnore` is `false` in `pom.xml`: a failing test fails the build.
