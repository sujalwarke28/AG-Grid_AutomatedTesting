# Troubleshooting

Problems actually encountered, with the real cause and the real fix. Ordered by
how likely you are to hit them.

## Quick triage

Run this first. If it passes, the whole stack works and your problem is
narrower than you think.

```bash
$ cd ~/Documents/STQA_MajorProject
$ ./scripts/run-selenium.sh --target local --suite smoke
```

---

## Installation and environment

### `zsh: command not found: mvn` / `node` / `jmeter`

Homebrew's `bin` is not on your `PATH`.

```bash
$ echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zshrc
$ source ~/.zshrc
```

Under Jenkins this is a different problem with a different fix — see
[JENKINS_IMPLEMENTATION.md](JENKINS_IMPLEMENTATION.md).

### `java -version` shows 17 or 1.8, not 21

Expected and harmless. `openjdk@21` is keg-only and is not on your `PATH` by
design. Every project script sets `JAVA_HOME` for itself. Confirm 21 exists:

```bash
$ /opt/homebrew/opt/openjdk@21/bin/java -version
```

### `UnsupportedClassVersionError`

Compiled for 21, run on an older JVM. Something overrode `JAVA_HOME`:

```bash
$ echo $JAVA_HOME
```

It must end in `/Contents/Home`. If you run Maven directly rather than through
the scripts:

```bash
$ JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home mvn test
```

### `No space left on device` / `ENOSPC`

```bash
$ df -h /System/Volumes/Data
$ python3 -m pip cache purge
$ npm cache clean --force
$ brew cleanup --prune=all
```

That reclaimed about 790 MB during development. Do **not** delete
`~/Library/Caches/com.microsoft.VSCode*.ShipIt` while VS Code is updating — it
is a live download, and removing it mid-update can break the editor.

### `Address already in use` on port 8000

Something else holds the harness port.

```bash
$ lsof -ti:8000
$ kill $(lsof -ti:8000)     # only if you recognise the process
```

A previous run that was interrupted with Ctrl-C can leave the harness behind.
`stop_harness` only kills the PID it started, so a stale one survives.

---

## Selenium

### `session not created: This version of ChromeDriver only supports Chrome version N`

Chrome updated itself. Selenium Manager usually re-resolves automatically; if a
stale driver is cached:

```bash
$ rm -rf ~/.cache/selenium
```

Then re-run. The next run needs network access to fetch a matching driver.

**Do not install ChromeDriver by hand.** A manually installed driver is the
most common cause of this error recurring permanently, because it takes
precedence over the one Selenium Manager would have chosen correctly.

### `element not interactable`

Three distinct causes were hit during development.

**A transparent element.** AG Grid renders the selection `<input>` with zero
area, and Selenium correctly refuses to click something invisible. The locator
must target the wrapper:

```java
By.cssSelector("div.ag-row[row-index='3'] div.ag-selection-checkbox div.ag-checkbox-input-wrapper")
```

**A key sent to a non-focusable container.** Sending ESCAPE to `div.ag-filter`
raises this. Send it to whatever has focus instead:

```java
new Actions(driver).sendKeys(Keys.ESCAPE).perform();
```

**`scrollIntoView` moving the target.** Inside an open popup, scrolling can move
the element out from under the click. Use `clickInPlace` for popup internals.

### A dropdown or filter picker will not open

You are using `clickWithJavascript`. A JavaScript `.click()` dispatches a
synthetic event that AG Grid's pickers ignore. Use `clickElement`, which
performs a native click. In this project only pagination arrows use the
JavaScript path.

### A test fails intermittently — passes alone, fails in the suite

Almost always a wait that checks for *stability* instead of *change*. See the
debounce discussion in [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md).

The fix is to wait for an observable change:

```java
int before = grid.body().reportedDataRowCount();
grid.filters().applyQuickFilter(term);
waits.until(d -> grid.body().reportedDataRowCount() != before, "row count to change");
```

Not to add a sleep. There is no `Thread.sleep` in this project and adding one
would hide the problem rather than fix it.

### A sort test fails on `remote` but passes on `local`

Check whether the column renders negatives in accounting notation: `($2,947)`
means −2947. This was a bug in **this project's** parser, not in AG Grid, and
it is fixed in `GridValues.parseNumber`. If you add a new numeric column, check
its formatting before trusting a sort assertion.

### A header count is twice what it should be

`div.ag-header-cell[col-id]` also matches floating-filter cells. The locator
needs `:not(.ag-floating-filter)`.

### Typing into a floating filter goes nowhere

A numeric column renders **two** floating-filter inputs, one `ag-hidden` for
the range's second bound. The locator must exclude it:

```
div.ag-floating-filter-input > div:not(.ag-hidden) input.ag-input-field-input
```

### A pagination test fails on data the previous test left behind

`resetGridState()` must return to page one. If you add a pagination test,
confirm `goToFirstPageIfNeeded()` still runs in the reset path — this leaked
once and produced a failure that looked like a pagination defect.

### `Filter type 'In range' not found`

AG Grid 36 names it **"Between"**. The error message raised by
`FilterComponent` lists the operators actually present in the popup, which is
how the real name was found. Read the message rather than guessing.

### Tests are skipped and you expected them to run

That is the feature-flag system working. Read the skip message: it names the
missing feature and the target. The public demo has no pagination and no column
filters. Run with `--target local` to exercise them.

---

## Cypress

### `Cypress.env is not a function`

Cypress 16 removed `Cypress.env()` for public configuration. Use
`Cypress.expose('key')` and pass values with `--expose key=value`.

### Cypress opens Electron instead of Chrome

Pass `--browser chrome`. All the project scripts already do; this only bites
when invoking `npx cypress run` by hand.

### `Cypress verification timed out`

The binary did not finish unpacking.

```bash
$ cd cypress && npx cypress verify
```

If it persists, `npx cypress install --force`.

### A `cy.get` fails on an empty grid

`cy.get` fails when nothing matches, which is a problem for a test asserting
that **zero** rows survive a filter. Query a container that always exists and
search within it — this is why `gridColumnValues` goes through `cy.get('body')`.

### `this.skip is not a function`

The test is an arrow function, which has no Mocha `this`. Write
`it('...', function () { ... })`.

### A sorting assertion fails intermittently against `remote`

You read the values once with `.then()` and asserted afterwards. Put the
comparison inside `.should()` so Cypress retries the whole thing — this is what
`cy.assertColumnOrdered` does.

### `ag-overlay-no-rows-center` does not exist

Removed in AG Grid 36. Assert on `div.ag-overlay` and its text content.

---

## JMeter

### The run completes and collects zero samples

Check the ConstantThroughputTimer. **A throughput of `0` means zero requests
per minute**: JMeter waits out the whole duration, sends nothing and exits
successfully. This cost three debugging rounds. All four scenarios in
`scripts/run-jmeter.sh` are paced at 120, and there is a comment saying never
to pass 0.

Two other causes, both also seen here: a mis-encoded loop controller, and a CSV
Data Set path that resolved relative to the wrong working directory.

### `SocketException: Connection reset` at 20+ threads

The server's accept backlog overflowed. Python's `HTTPServer` defaults to a
listen backlog of 5. Fixed in `local-app/server.py`:

```python
protocol_version = "HTTP/1.1"
request_queue_size = 128
```

If you see this against a different server, it is a finding about that server,
not a JMeter problem.

### A JSONPath assertion fails on valid responses

Check that the assertion does not encode an assumption the request contradicts.
Asserting `$.total == 1000` failed here because the sampler filters by country,
so the total legitimately varies. The assertion now checks the field's shape,
`^[0-9]+$`.

### Lots of WARN lines on startup

```
WARN StatusConsoleListener The use of package scanning to locate plugins is deprecated
WARNING: package sun.awt.X11 not in java.desktop
```

Normal on a modern JDK. Not failures.

---

## Jenkins

### Build fails with `mvn: command not found`

Jenkins under `brew services` is a LaunchAgent and does not read your shell
profile. Its `PATH` is minimal. The pipeline sets `PATH` and `JAVA_HOME`
explicitly in its `environment` block; if you edited that block, restore it.

### Chrome fails to launch under Jenkins

A LaunchAgent has no window server session, so headed Chrome cannot start.
`BROWSER_HEADLESS=true` must stay set in the pipeline environment. This is not
a performance choice — headless is the only mode that works there.

### `Project directory could not be resolved`

Create the pointer file:

```bash
$ echo "$HOME/Documents/STQA_MajorProject" > ~/.jenkins/ag-grid-project-dir.txt
```

Or set the `PROJECT_DIR` build parameter.

### `No test report files were found`

With `allempty: false`, this means the suites did not run. Look at the stage
log above it: the real failure is earlier, usually a missing tool.

### `archiveArtifacts` archives nothing

The pattern was wrapped across lines. Jenkins does not strip the leading
whitespace of a continued Groovy string. Keep it on one line.

### Jenkins job URLs return 403

Jenkins is configured with `denyAnonymousReadAccess=true`. Log in through the
UI at <http://localhost:8080>. If you have lost the password:

```bash
$ cat ~/.jenkins/secrets/initialAdminPassword   # only on a fresh install
```

For an established instance, recovery means editing `~/.jenkins/config.xml` to
disable security temporarily, restarting, and resetting the account.

---

## Still stuck

In order:

1. Read the assertion message. The framework's errors name expected and actual
   values, and `firstOrderingBreach` names the exact position of a defect.
2. Open the failure screenshot in `reports/selenium/screenshots/`. Two real
   defects in this project were found by looking at one.
3. Run headed: `--headed`. Watching it happen often answers the question in
   seconds.
4. Run one test alone, to separate a genuine failure from state leaking between
   tests.
5. Inspect the DOM yourself:
   ```bash
   $ "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
       --headless --dump-dom https://www.ag-grid.com/example/ | grep -o 'ag-[a-z-]*' | sort -u
   ```
   Every selector correction in this project came from evidence like that
   rather than from guessing.
