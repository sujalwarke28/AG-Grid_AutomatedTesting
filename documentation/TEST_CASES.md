# Test cases

Every automated check in the project, with its id, what it asserts, and which
targets it runs against.

- **Both** — runs on `local` and `remote`
- **Local only** — skipped on `remote` with a reason, because the public demo
  does not provide the feature
- **Remote only** — not applicable to the local harness

Totals: **43 Selenium** + **39 Cypress** = **82 automated checks**.

---

## Module 1 — Selenium (TestNG), 43 tests

### SortingTest — 9 tests, all targets

| ID | Test | Assertion |
|----|------|-----------|
| SEL-SRT-01 | `gridLoadsWithNoSortApplied` | No data column reports `aria-sort` other than `none` on load |
| SEL-SRT-02 | `sortTextColumnAscendingOrdersDisplayedValues` | After one header click, displayed values are in A–Z order |
| SEL-SRT-03 | `sortTextColumnDescendingOrdersDisplayedValues` | After two clicks, values are in Z–A order |
| SEL-SRT-04 | `togglingSortReversesTheDisplayedOrder` | Descending output is the reverse of ascending, not merely different |
| SEL-SRT-05 | `repeatedClicksCycleThroughSortStates` | `aria-sort` cycles ascending → descending → none |
| SEL-SRT-06 | `sortNumericColumnAscendingOrdersByNumericValue` | Numeric column orders by parsed value, not lexically |
| SEL-SRT-07 | `sortNumericColumnDescendingOrdersByNumericValue` | The same, descending |
| SEL-SRT-08 | `sortHoldsAcrossVirtualisedRows` | Order holds in rows reached only by scrolling |
| SEL-SRT-09 | `sortingOneColumnDoesNotSortAnother` | Other columns still report `aria-sort="none"` |

SEL-SRT-06 is the test that caught a bug in **this project's own** number
parser: AG Grid renders negatives in accounting notation, `($2,947)`, and the
parser read it as positive 2947. `GridValues.parseNumber` now treats enclosing
parentheses as a negative sign. The grid was correct; the test was not.

### FilteringTest — 9 tests

| ID | Test | Assertion | Targets |
|----|------|-----------|---------|
| SEL-FLT-01 | `quickFilterReducesReportedRowCount` | `aria-rowcount` falls after filtering | Both |
| SEL-FLT-02 | `quickFilterResultsAllMatchTheSearchTerm` | Every surviving row contains the term | Both |
| SEL-FLT-03 | `quickFilterWithNoMatchesLeavesNoRows` | A nonsense term leaves zero rows and the no-rows overlay | Both |
| SEL-FLT-04 | `clearingQuickFilterRestoresAllRows` | Count returns to its original value | Both |
| SEL-FLT-05 | `columnTextFilterMatchesOnlyItsOwnColumn` | A filter on one column does not constrain another | Local only |
| SEL-FLT-06 | `filteredColumnShowsActiveFilterIndicator` | AG Grid's active-filter icon appears on that column | Local only |
| SEL-FLT-07 | `numericRangeFilterKeepsOnlyValuesInRange` | With "Between" from/to, every value lies inside | Local only |
| SEL-FLT-08 | `filtersOnTwoColumnsCombine` | Both conditions hold simultaneously | Local only |
| SEL-FLT-09 | `numericFilterReducesRowCount` | A numeric filter lowers the total | Local only |

SEL-FLT-07 required discovering that AG Grid 36 names the two-ended numeric
operator **"Between"**, not "In range". The error message raised by the page
object lists the operators actually present, which is how the real name was
found.

### PaginationTest — 7 tests, local only

| ID | Test | Assertion |
|----|------|-----------|
| SEL-PAG-01 | `paginationPanelReportsTheFullDataset` | The panel's total equals the dataset size |
| SEL-PAG-02 | `firstPageHoldsOneFullPageOfRows` | Page one holds exactly the page size |
| SEL-PAG-03 | `nextPageAdvancesThePageAndTheRowWindow` | Page number increments and the first row changes |
| SEL-PAG-04 | `previousPageReturnsToTheEarlierWindow` | Paging back restores the earlier rows exactly |
| SEL-PAG-05 | `lastAndFirstPageNavigationReachBothEnds` | Last and first buttons reach both ends |
| SEL-PAG-06 | `changingPageSizeChangesRowsPerPage` | Choosing a new size changes rows rendered |
| SEL-PAG-07 | `pageCountRecalculatesAfterPageSizeChange` | Total pages = ceil(rows ÷ size) |

All seven are skipped on `remote`, each with:
`NOT VERIFIED on target 'remote': this target does not provide the
'pagination' feature. Run with -Dtarget=local to verify it.`

### RowSelectionTest — 7 tests, all targets

| ID | Test | Assertion |
|----|------|-----------|
| SEL-ROW-01 | `noRowsSelectedInitially` | A reset grid reports nothing selected |
| SEL-ROW-02 | `selectingASingleRowSelectsOnlyThatRow` | Exactly one `aria-selected="true"` |
| SEL-ROW-03 | `selectingMultipleRowsSelectsAllOfThem` | Several rows select independently |
| SEL-ROW-04 | `deselectingARowClearsItsSelection` | A second click clears it |
| SEL-ROW-05 | `deselectingOneRowLeavesTheOthersSelected` | Deselection does not cascade |
| SEL-ROW-06 | `headerCheckboxSelectsAndClearsRows` | Header checkbox selects all, then clears all |
| SEL-ROW-07 | `selectionSurvivesScrolling` | Selection persists when the row leaves and re-enters the DOM |

SEL-ROW-07 is specifically a virtualisation test: the selected row is destroyed
and recreated by scrolling, and AG Grid must restore its state.

### DataValidationTest — 8 tests

| ID | Test | Assertion | Targets |
|----|------|-----------|---------|
| SEL-DAT-01 | `gridRendersTheExpectedColumns` | Every configured `col-id` is present | Both |
| SEL-DAT-02 | `everyColumnHeaderHasATitle` | No header is blank | Both |
| SEL-DAT-03 | `reportedRowCountMeetsTheConfiguredMinimum` | At least the configured minimum rows | Both |
| SEL-DAT-04 | `gridVirtualisesItsRows` | Rendered rows are far fewer than reported rows |  Both |
| SEL-DAT-05 | `keyColumnsHaveValuesInEveryRenderedRow` | No empty cell in the key columns | Both |
| SEL-DAT-06 | `numericColumnValuesAreAllNumeric` | Every value in the numeric column parses | Both |
| SEL-DAT-07 | `rowCountsAgreeBetweenAriaAndPagination` | ARIA count and pagination total agree | Local only |
| SEL-DAT-08 | `cellReadsAreConsistentAcrossAccessPaths` | A cell read by row index equals the same cell read by column scan | Both |

SEL-DAT-04 asserts that virtualisation *is happening* — it is a check on the
assumption the rest of the suite depends on. SEL-DAT-08 validates the
framework's own two read paths against each other.

### ColumnOperationsTest — 3 tests, all targets

| ID | Test | Assertion |
|----|------|-----------|
| SEL-COL-01 | `allDataColumnsAreSortable` | Every data column advertises sortability |
| SEL-COL-02 | `draggingTheResizeHandleWidensTheColumn` | Dragging the handle increases the width |
| SEL-COL-03 | `sortingDoesNotChangeColumnWidths` | Widths are unchanged by sorting |

### Selenium suites

| Suite | Tests | Purpose |
|-------|------:|---------|
| `smoke.xml` | 5 | Environment gate, ~15 s |
| `regression.xml` | 43 | Full run |

---

## Module 2 — Cypress, 39 tests

### 01-grid-rendering.cy.js — 7 tests, all targets

| ID | Test |
|----|------|
| CY-RND-01 | Renders a grid wrapper with the expected ARIA roles |
| CY-RND-02 | Renders every configured column with a visible header |
| CY-RND-03 | Marks every data column as sortable |
| CY-RND-04 | Exposes `aria-sort` on each data column |
| CY-RND-05 | Virtualises rows instead of rendering the whole dataset |
| CY-RND-06 | Gives every rendered row a unique `row-index` and `row-id` |
| CY-RND-07 | Fills every cell of the key columns in the rendered rows |

### 02-sorting.cy.js — 6 tests, all targets

| ID | Test |
|----|------|
| CY-SRT-01 | Sorts a text column ascending and reorders displayed values |
| CY-SRT-02 | Sorts a text column descending and reorders displayed values |
| CY-SRT-03 | Cycles ascending → descending → unsorted |
| CY-SRT-04 | Sorts a numeric column by value, not by formatted text |
| CY-SRT-05 | Actually reverses the top row when direction flips |
| CY-SRT-06 | Leaves other columns unsorted |

Sorting assertions go through `cy.assertColumnOrdered`, a *retrying* assertion.
A plain read-then-check failed intermittently against the live demo by reading
mid-render; letting Cypress retry the whole comparison removed the flake
without a single fixed delay.

### 03-filtering.cy.js — 9 tests

| ID | Test | Targets |
|----|------|---------|
| CY-FLT-01 | Narrows the dataset when a quick filter term is typed | Both |
| CY-FLT-02 | Leaves only rows that genuinely contain the term | Local only |
| CY-FLT-03 | Matches rows the user cannot fully see when columns are hidden | **Remote only** |
| CY-FLT-04 | Leaves no rows at all when nothing matches | Both |
| CY-FLT-05 | Restores the whole dataset when the filter is cleared | Both |
| CY-FLT-06 | Restricts a column filter to its own column | Local only |
| CY-FLT-07 | Marks a filtered column with the active-filter indicator | Local only |
| CY-FLT-08 | Combines filters across two columns | Local only |
| CY-FLT-09 | Matches exactly on a numeric value taken from the grid itself | Local only |

CY-FLT-02 and CY-FLT-03 are the pair worth explaining in the viva. The public
demo defines 22 columns and shows only some; AG Grid's quick filter searches
the underlying **row data**, not the rendered cells, so a row can legitimately
match on a hidden column. Asserting "the term is visible in the row" is
therefore correct on `local` and wrong on `remote`. Rather than weaken the
assertion for both, the suite runs the strict version where every column is
visible and the weaker count-based version where they are not. The
`allColumnsVisible` flag selects between them.

CY-FLT-09 reads a value out of the grid and filters on it, instead of using a
literal. AG Grid's numeric filter defaults to "equals", and a hard-coded value
matched nothing — a test that failed for a reason that had nothing to do with
the grid.

### 04-pagination.cy.js — 6 tests, local only

| ID | Test |
|----|------|
| CY-PAG-01 | Shows a pagination panel summarising the whole dataset |
| CY-PAG-02 | Disables the backward controls on the first page |
| CY-PAG-03 | Advances the row window on next page |
| CY-PAG-04 | Returns to the same first page when paging back |
| CY-PAG-05 | Reaches the end of the dataset on the last page |
| CY-PAG-06 | Changes rows per page when the page size changes |

### 05-row-selection.cy.js — 7 tests, all targets

| ID | Test |
|----|------|
| CY-ROW-01 | Starts with nothing selected |
| CY-ROW-02 | Selects exactly the row whose checkbox is clicked |
| CY-ROW-03 | Selects several rows independently |
| CY-ROW-04 | Clears a selection when clicked again |
| CY-ROW-05 | Keeps the remaining rows selected when one is deselected |
| CY-ROW-06 | Keeps the accessible state and the visual state in agreement |
| CY-ROW-07 | Selects every row in the dataset from the header checkbox |

CY-ROW-06 has no Selenium counterpart: it checks that `aria-selected` and the
checkbox's rendered class agree, so a grid that *looks* selected but does not
*report* selected would fail.

### 06-data-contract.cy.js — 4 tests, local only

| ID | Test | Assertion |
|----|------|-----------|
| CY-NET-01 | Renders exactly the rows the data request returned | Intercepts the row fetch and compares the payload against the rendered cells |
| CY-NET-02 | Shows the no-rows overlay when the request returns an empty set | Stubs `[]`; expects `div.ag-overlay` to read "No Rows To Show" |
| CY-NET-03 | Keeps the grid shell intact when the request fails | Stubs HTTP 500; expects headers to survive and no crash |
| CY-NET-04 | Serves a data API whose paging and sorting agree with its own contract | Calls `/api/rows` directly and checks the contract |

**This spec is the clearest justification for running Cypress alongside
Selenium.** CY-NET-02 and CY-NET-03 test states that cannot be produced by
clicking: there is no sequence of UI actions that makes a server return 500.
Selenium drives the browser from outside and cannot reach them at all.

The specs are skipped on `remote`, because the public demo bundles its data
into its JavaScript — there is no request to intercept. The skip message says
exactly that.

---

## Module 3 — JMeter, 4 scenarios × 3 requests

| Scenario | Threads | Ramp-up | Duration | Purpose |
|----------|--------:|--------:|---------:|---------|
| `baseline` | 1 | 1 s | 30 s | Uncontended reference |
| `low` | 5 | 5 s | 45 s | Light concurrency |
| `moderate` | 20 | 10 s | 60 s | Sustained concurrency |
| `concurrent` | 50 | 10 s | 45 s | Controlled burst |

Each thread issues three requests:

| # | Request | Why |
|---|---------|-----|
| 1 | GET page shell | Static asset path |
| 2 | GET rows (filter + sort + page) | The query path a grid interaction triggers |
| 3 | GET summary (full scan) | A deliberately heavier aggregate |

Request 2 draws its filter, sort and page parameters from
`jmeter/test-data/query-mix.csv`, so threads do not all request identical data
and server-side caching cannot flatter the result. Request 3 asserts via
JSONPath that `$.total` matches `^[0-9]+$`.

All four scenarios are **paced** by a ConstantThroughputTimer. This is not
decoration: a throughput of `0` causes JMeter to collect zero samples and exit
successfully, which cost three debugging rounds before being bisected.

---

## Coverage by feature

| Feature | Selenium | Cypress | Both? |
|---------|---------:|--------:|-------|
| Rendering / structure | 5 | 7 | yes |
| Sorting | 9 | 6 | yes |
| Filtering | 9 | 9 | yes |
| Pagination | 7 | 6 | yes |
| Row selection | 7 | 7 | yes |
| Data integrity | 3 | — | Selenium |
| Column operations | 3 | — | Selenium |
| Network / data contract | — | 4 | **Cypress only** |
| **Total** | **43** | **39** | **82** |

## Last recorded execution

| Suite | Target | Passed | Failed | Skipped | Duration |
|-------|--------|-------:|-------:|--------:|---------:|
| Selenium regression | remote | 30 | 0 | 13 | 3 min 9 s |
| Selenium regression | local | 43 | 0 | 0 | 1 min 48 s |
| Cypress | remote | 24 | 0 | 15 | 1 min 28 s |
| Cypress | local | 38 | 0 | 1 | 10 s |
| Selenium smoke | local | 5 | 0 | 0 | 14.7 s |

The 13 Selenium skips on `remote` are 7 pagination + 1 count-agreement + 5
column-filter tests. The 15 Cypress skips are 6 pagination + 4 column-filter +
4 data-contract + CY-FLT-02. The single `local` skip is CY-FLT-03, which is
only meaningful where columns are hidden.
