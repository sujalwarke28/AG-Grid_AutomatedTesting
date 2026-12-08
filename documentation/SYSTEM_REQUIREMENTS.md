# System requirements

## The machine this was built and verified on

| | |
|---|---|
| Model | MacBook Air, Apple M2 |
| Architecture | ARM64 (Apple Silicon) |
| OS | macOS (Darwin 27.2) |
| Browser | Google Chrome, current stable |
| Editor | VS Code |

Everything in this project was run on that machine. Where a result is quoted,
it was measured there.

## Minimum requirements

| Resource | Minimum | Notes |
|----------|---------|-------|
| OS | macOS 12+, or Linux | Windows needs path changes in the scripts |
| CPU | Any dual-core | Chrome is the bottleneck, not the tests |
| RAM | 8 GB | Jenkins plus Chrome plus a JVM is about 3 GB |
| Free disk | 2 GB before install | ~1.5 GB of tooling, plus reports |
| Network | Needed on first build | And for every `remote` target run |

### Why the disk figure matters

This was a real constraint during development: the machine dropped to 241 MB
free mid-build. The large items are unavoidable and cached globally rather than
per project:

| Path | Size | Regenerates? |
|------|------|--------------|
| `~/.m2/repository` | ~260 MB | Yes, by re-running Maven online |
| `~/Library/Caches/Cypress` | ~525 MB | Yes, by `npx cypress install` |
| JDK 21 | ~330 MB | Yes, `brew install openjdk@21` |
| JMeter | ~150 MB | Yes |
| Jenkins + its home | ~110 MB + job history | Job history does **not** regenerate |

Everything in that table except Jenkins job history can be deleted and rebuilt.
See the uninstall section of
[SETUP_AND_CONFIGURATION.md](SETUP_AND_CONFIGURATION.md).

## Software versions

Pinned, verified working:

| Software | Version | Pinned where |
|----------|---------|--------------|
| Java (OpenJDK) | 21 | `selenium/pom.xml` → `maven.compiler.release` |
| Apache Maven | 3.9.x | — |
| Selenium Java | 4.33.0 | `selenium/pom.xml` |
| TestNG | 7.11.0 | `selenium/pom.xml` |
| Maven Surefire | 3.5.6 | `selenium/pom.xml` |
| SLF4J Simple | 2.0.17 | `selenium/pom.xml` |
| Node.js | 22+ | — |
| Cypress | 16.x | `cypress/package.json` |
| Apache JMeter | 5.6.x | — |
| Jenkins LTS | 2.5xx | — |
| Python | 3.9+ | Standard library only |
| AG Grid (the AUT) | 36.3.0 | Both targets, so results are comparable |

### ChromeDriver is not in that list

Deliberately. Selenium 4 ships **Selenium Manager**, which detects the
installed Chrome and downloads a matching driver on first use, caching it in
`~/.cache/selenium`. No driver binary is committed, no `WebDriverManager`
dependency is declared, and no driver path is configured anywhere.

The consequence worth knowing: the **first** Selenium run on a new machine
needs network access even against the `local` target, because Selenium Manager
has to fetch the driver. Subsequent runs work offline.

## Required network access

| Target | What it reaches |
|--------|-----------------|
| First build | `repo.maven.apache.org`, `registry.npmjs.org`, `storage.googleapis.com` (Chrome driver) |
| `-Dtarget=remote` | `https://www.ag-grid.com/example/` |
| `-Dtarget=local` | `127.0.0.1:8000` only |
| JMeter | `127.0.0.1:8000` only |

JMeter never sends load to `ag-grid.com`. That is a stated constraint of the
project and is enforced by the scenario definitions in
`scripts/run-jmeter.sh`, which point only at localhost.

## Ports used

| Port | Used by | Conflict shows up as |
|------|---------|----------------------|
| 8000 | Local AG Grid harness | `Address already in use` from `scripts/lib-common.sh` |
| 8080 | Jenkins | Jenkins fails to start, or you reach someone else's app |

If 8000 is taken, change `target.url` in `config/local.properties`, the
`TARGETS.local` entry in `cypress/cypress.config.js`, and the `-Jhost`/`-Jport`
defaults in `scripts/run-jmeter.sh`.

## Permissions needed

- **Admin password**, once, to install Homebrew.
- **No `sudo` for anything else.** Every tool installs into `/opt/homebrew`,
  and every script writes only inside the project or into per-user caches.
- Jenkins runs as your own user via `brew services`, which is why it can read
  the project directory at all. A root-installed Jenkins would not be able to.

## Verifying the environment in one command

*Where:* project root.

```bash
$ ./scripts/run-selenium.sh --target local --suite smoke
```

If that reports 5 passed, then Java, Maven, Selenium Manager, Chrome, Python
and the harness are all working. It is the fastest full-stack check available.

The Jenkins pipeline performs the equivalent check in its own first stage,
**Environment validation**, so a misconfigured machine fails there with a clear
message rather than part-way through a test suite.
