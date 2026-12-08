# Future scope

What this framework does not do, in rough order of how much each would add.

## 1. Browser-side performance measurement

**The clearest gap.** JMeter times HTTP responses; nothing in the project
measures how long AG Grid takes to sort 1,000 rows, rebuild its virtualised row
window, or repaint after a filter. That is the performance a user actually
experiences, and the current answer is "not measured".

Cypress could close this, because it runs inside the page and has access to the
browser's own timing APIs:

```javascript
cy.window().then((win) => {
  win.performance.mark('sort-start');
  cy.sortColumn('bankBalance', 'ascending').then(() => {
    win.performance.mark('sort-end');
    win.performance.measure('sort', 'sort-start', 'sort-end');
    const [m] = win.performance.getEntriesByName('sort');
    expect(m.duration, 'sort duration').to.be.lessThan(500);
  });
});
```

Plus Navigation Timing for initial load and first contentful paint. This is the
one addition that would change what the project can claim, rather than
extending what it already claims.

## 2. Cross-browser execution

Chrome only, as specified. Firefox and WebKit would answer a question the
project currently cannot: whether a behaviour is AG Grid's or Chrome's.

Selenium needs only a factory change:

```java
case "firefox" -> new FirefoxDriver(firefoxOptions());
case "edge"    -> new EdgeDriver(edgeOptions());
```

Cypress supports Firefox and WebKit through `--browser`. The real cost is
reporting: results have to be attributed per browser, or a failure on one
browser becomes an unattributed suite failure.

## 3. Visual regression testing

Every current test asserts behaviour. None asserts appearance, so a stylesheet
change that misaligns every column would pass all 82 checks.

Screenshot comparison with a committed baseline would catch that. It was left
out deliberately: baseline images are large, they need review on every
intentional change, and they are the flakiest category of test in common use.
Worth adding only alongside a policy for who approves a baseline update.

## 4. Running the suites in parallel

Selenium takes 1 min 48 s locally and 3 min 9 s against the demo, almost all
of it waiting on the browser. TestNG can parallelise by class:

```xml
<suite name="regression" parallel="classes" thread-count="3">
```

Each class already builds its own browser, so the main work is making the
harness safe for concurrent reads — it is read-only, so this is close to free.

Cypress parallelisation needs multiple spec processes, which costs memory the
development machine did not have.

## 5. Accessibility testing

The framework reads ARIA attributes constantly but never audits them.
`cypress-axe` would add WCAG checks for about twenty lines of setup:

```javascript
cy.injectAxe();
cy.checkA11y('div.ag-root-wrapper');
```

A natural fit, given that the whole selector strategy already rests on AG
Grid's accessibility contract. The finding would be about AG Grid's
accessibility rather than about this framework, which makes it genuinely new
coverage.

## 6. Data-driven test expansion

Several tests use one representative value — one filter term, one numeric
range. TestNG `@DataProvider` would widen that cheaply:

```java
@DataProvider(name = "filterTerms")
public Object[][] filterTerms() {
    return new Object[][] {{"an"}, {"Argentina"}, {"zz-no-match"}, {"ÉÀ"}};
}
```

The caveat is the project's own rule against meaningless tests. Ten
parameterised runs of the same assertion are not ten tests. This is worth doing
only where the parameters probe genuinely different behaviour — Unicode,
whitespace, regex metacharacters — rather than to raise a count.

## 7. Containerisation

Excluded by the specification, and the exclusion is defensible: Docker on Apple
Silicon runs a Linux VM, which costs several gigabytes the machine did not
have, and the project already solves reproducibility by pinning versions and
setting `JAVA_HOME` per process.

If it were allowed, the argument for it would be CI on a machine that is not
this one.

## 8. CI beyond a local Jenkins

GitHub Actions would give per-commit runs, hosted browsers and no local
service. It is excluded here — the specification requires Jenkins and forbids
cloud — but it is the obvious next step for a project that outlives a semester.

Jenkins' own next step is simpler: the pipeline is currently a pasted script.
Pointing it at a Git repository with `Jenkinsfile` under version control would
make the pipeline itself reviewable, which is the thing a pasted script is not.

## 9. Test-data variation

The dataset is 1,000 rows from a fixed seed, which is what makes failures
reproducible. It does not probe scale or awkward content.

Two directions: larger datasets — 10,000 and 100,000 rows — to find where
virtualisation strains; and deliberately hostile content — empty strings, very
long strings, right-to-left text, emoji, `NULL`-like values — which is where
grids usually break.

The seed must stay fixed for each dataset. Random data makes a failure
unreproducible, which costs more than the variety gains.

## 10. Reporting

Current reporting is each tool's own output plus Jenkins. Adding Allure would
merge Selenium and Cypress into one report with history and trends.

Deliberately not done. A separate dashboard is excluded by the specification,
and more to the point it is a second application to maintain that tests
nothing. The existing JUnit XML already gives Jenkins a unified trend, which is
most of the benefit for none of the cost.

---

## If only one thing were added

**Browser-side performance measurement.** Everything else on this list extends
coverage the project already has in some form. That one closes a gap the
project currently has to state as a limitation — and it needs no new tool, only
Cypress and the browser's own timing API.
