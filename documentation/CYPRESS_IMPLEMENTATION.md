# Cypress implementation

Module 2. 39 tests across six specs.

## Running it

*Where:* project root.

```bash
$ ./scripts/run-cypress.sh --target local      # default
$ ./scripts/run-cypress.sh --target remote
$ ./scripts/run-cypress.sh --target local --headed
$ ./scripts/run-cypress.sh --target local --spec cypress/e2e/03-filtering.cy.js
```

Or directly, from `cypress/`:

```bash
$ npx cypress run --browser chrome --expose target=local
$ npx cypress open                              # interactive runner
```

## Why Cypress as well as Selenium

Not to repeat the Selenium suite in another language. Cypress runs **inside the
page's event loop**, which buys three things Selenium cannot provide:

1. **Network interception.** `cy.intercept` can stub the grid's data request —
   return an empty array, return HTTP 500 — and observe how the grid copes.
   There is no sequence of clicks from outside the browser that makes a server
   fail. `06-data-contract.cy.js` exists entirely in this gap.
2. **Retrying assertions.** `cy.get(...).should(...)` re-queries and re-asserts
   until it passes or times out. That removes a whole class of
   read-at-the-wrong-moment flakiness without any fixed delay.
3. **A second, independent reading.** Where both suites cover a feature, they
   do so through different machinery. Agreement is corroboration; disagreement
   would be a finding about the grid or about one of the suites.

## Structure

```
cypress/
├── cypress.config.js         Targets, features, timeouts, reporter
├── package.json              Cypress pinned here
└── cypress/
    ├── e2e/
    │   ├── 01-grid-rendering.cy.js    7 tests
    │   ├── 02-sorting.cy.js           6
    │   ├── 03-filtering.cy.js         9
    │   ├── 04-pagination.cy.js        6
    │   ├── 05-row-selection.cy.js     7
    │   └── 06-data-contract.cy.js     4
    └── support/
        ├── e2e.js            Loaded before every spec
        ├── commands.js       Custom commands
        ├── selectors.js      Every selector
        └── values.js         parseNumber, firstOrderingBreach
```

`selectors.js` and `values.js` mirror the Selenium module's `GridLocators` and
`GridValues`. The duplication is deliberate: the two modules must be able to
disagree, and sharing an implementation would hide a bug in both at once. The
accounting-notation fix had to be applied in both files, and that is the
correct cost of independence.

## Configuration, and a Cypress 16 change

`cypress.config.js` holds a `TARGETS` map:

```javascript
const TARGETS = {
  local: {
    baseUrl: 'http://127.0.0.1:8000',
    path: '/index.html',
    features: { pagination: true, columnFilter: true, quickFilter: true,
                rowSelection: true, allColumnsVisible: true },
    columns: { text: 'name', secondary: 'country', numeric: 'bankBalance' },
    expectedRowCount: 1000,
  },
  remote: { /* pagination: false, columnFilter: false, allColumnsVisible: false */ },
};
```

**Cypress 16 removed `Cypress.env()`.** Public configuration now travels
through the top-level `expose` option and is read with `Cypress.expose('key')`;
`env` is reserved for secrets, of which this project has none. `setupNodeEvents`
resolves the chosen target and writes the rest of the values into
`config.expose` before the specs load.

Two other version-driven choices:

- **Chrome, not Electron.** Cypress's bundled Electron is deprecated for this
  purpose and renders differently from the browser Selenium drives. Every
  script passes `--browser chrome`, so both modules test the same engine.
- **The local harness is the default target here**, unlike Selenium, which
  defaults to `remote`. Cypress runs inside the page, where a third-party
  site's analytics, service workers and cross-origin requests make it the less
  reliable environment for an in-page runner. The harness also gives Cypress
  the full feature set. The remote target still runs on demand, and 24 tests
  pass there.

## Custom commands

In `support/commands.js`:

| Command | Does |
|---------|------|
| `cy.openGrid()` | Visits the target and waits for the grid to render |
| `cy.resetGrid()` | Clears filters, sorts, selection; returns to page one |
| `cy.gridColumnValues(colId)` | Reads a column's rendered values |
| `cy.gridReportedRowCount()` | Reads `aria-rowcount`, minus header rows |
| `cy.gridAriaRowCount()` | The raw attribute |
| `cy.assertColumnOrdered(colId, ascending)` | Retrying ordering assertion |
| `cy.sortColumn(colId, direction)` | Clicks to reach a sort state |
| `cy.applyQuickFilter(term)` / `cy.clearQuickFilter()` | Quick filter |
| `cy.applyColumnFilter(colId, ...)` | Column filter through the popup |
| `cy.requireFeature(name)` | Skips with a reason if unsupported |

### The synchronisation pattern

This is the part worth reading closely. The filter and sort commands do not
wait for the grid to go quiet; they wait for the row count to **change**:

```javascript
cy.get(selectors.gridRoot).should('not.have.attr', 'aria-rowcount', before);
```

That cannot succeed before the filter has taken effect, however slow the
machine. The earlier version waited for stability and intermittently read
pre-filter data through AG Grid's ~500 ms input debounce.

The diagnostic that settled it is worth mentioning in the viva: the quick
filter looked broken against the public demo, and a throwaway spec that logged
the row count every 250 ms showed it working correctly after about 2.5 seconds.
Nothing was broken except the test's idea of when to look.

Ordering assertions use the same principle through Cypress's own retry:

```javascript
cy.get(selectors.cellsFor(colId)).should((cells) => {
  const breach = firstOrderingBreach([...cells].map(t), ascending);
  expect(breach, 'ordering').to.equal(null);
});
```

Because the callback is inside `should`, Cypress re-queries the cells and
re-runs the comparison until it holds. A `then` would have read once and failed
intermittently against the live site — which it did, before this change.

`gridColumnValues` deliberately queries through `cy.get('body')` and then
searches within it, so that a grid with **zero** rows yields an empty array
rather than failing the query. CY-FLT-04 asserts that a nonsense filter leaves
no rows, and a command that cannot represent "no rows" cannot express it.

## Feature gating

```javascript
Cypress.Commands.add('requireFeature', (name) => {
  const features = Cypress.expose('features');
  if (!features[name]) {
    cy.log(`NOT VERIFIED on target '${Cypress.expose('targetName')}': ` +
           `this target does not provide '${name}'.`);
    cy.state('runnable').skip();
  }
});
```

Tests needing `this.skip()` directly are written as `function () {}` rather
than arrow functions, because an arrow function has no Mocha `this`. There is a
comment saying so at each site, since the inconsistency otherwise looks like
sloppiness.

## The data-contract spec

`06-data-contract.cy.js`, four tests, the module's strongest justification:

```javascript
cy.intercept('GET', '**/data/employees.json', { body: [] }).as('empty');
cy.openGrid();
cy.wait('@empty');
cy.get('div.ag-overlay').should('contain.text', 'No Rows To Show');
```

| Test | Stub | Expectation |
|------|------|-------------|
| CY-NET-01 | pass through, observe | Rendered cells match the payload |
| CY-NET-02 | `[]` | No-rows overlay appears |
| CY-NET-03 | HTTP 500 | Grid shell and headers survive; no crash |
| CY-NET-04 | none; direct request | `/api/rows` paging and sorting match its contract |

CY-NET-02 is also where a selector lesson landed: `ag-overlay-no-rows-center`
does not exist in AG Grid 36. The failure screenshot showed the overlay
rendering correctly, and the assertion now targets `div.ag-overlay` and its
text.

These four specs are skipped against `remote` — the public demo bundles its
data into its JavaScript, so there is no request to intercept — and the skip
message says precisely that rather than just "skipped".

## Reporting

| Output | Path |
|--------|------|
| JUnit XML, one per spec | `reports/cypress/junit/cypress-[hash].xml` |
| Failure screenshots | `reports/cypress/screenshots/` |
| Video | Disabled |

The JUnit reporter is configured with a `[hash]` in the filename so parallel
spec runs cannot overwrite each other. Jenkins consumes these through the same
`junit` step it uses for TestNG, so both modules appear in one trend graph.

Video recording is off deliberately: it costs seconds per spec and disk this
machine did not have, and the failure screenshot plus the assertion message
have been sufficient for every defect found during development.

## Results

| Target | Passed | Failed | Skipped | Duration |
|--------|-------:|-------:|--------:|---------:|
| local | 38 | 0 | 1 | 10 s |
| remote | 24 | 0 | 15 | 1 min 28 s |

Ten seconds for 38 browser tests is the clearest practical difference between
the two modules: in-page execution with no WebDriver round trip is roughly an
order of magnitude faster than the equivalent Selenium run.

The single `local` skip is CY-FLT-03, which is only meaningful on a target with
hidden columns. The 15 remote skips are 6 pagination, 4 column filter, 4
data-contract, and CY-FLT-02.
