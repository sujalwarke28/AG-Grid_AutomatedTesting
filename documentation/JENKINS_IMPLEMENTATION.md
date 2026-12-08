# Jenkins implementation

Module 4. One parameterised pipeline that runs any subset of the other three.

## Verification status — read this first

| Item | Status |
|------|--------|
| `jenkins/Jenkinsfile` written, 340 lines | Done |
| Groovy syntax validated | Done |
| All three modules verified to run under Jenkins' restricted environment | Done |
| Job created in Jenkins and a build executed | **Done — build #2, 2026-12-09** |

The job `AG-Grid-Quality-Analysis` exists on the local Jenkins 2.555.3 instance
and has been built. Every figure below came from a real build.

### Build #2 — `RUN_ALL`, 2026-12-09

| Stage | Result | Detail |
|-------|--------|--------|
| Resolve workspace | PASSED | Resolved via the pointer file |
| Validate environment | PASSED | java, mvn, node, npm, python3, jmeter all found |
| Selenium (`remote`, regression) | PASSED | 43 tests: 30 passed, 0 failed, 13 skipped — 3 min 18 s |
| Cypress (`local`) | PASSED | 39 tests: 38 passed, 0 failed, 1 skipped — 12.9 s |
| JMeter | PASSED | 4 scenarios, 6731 samples, 0.00% errors |
| Collect reports | PASSED | JUnit XML published, artefacts archived |

**Pipeline result: SUCCESS**, total duration about 7 minutes.

Build #1 failed, and the fix is recorded under "The report-path defect" below.
It is worth reading: it is the only defect in this project that could not have
been found by any means other than running the pipeline.

## Parameters

| Parameter | Type | Choices | Default |
|-----------|------|---------|---------|
| `EXECUTION_MODE` | choice | `RUN_ALL`, `RUN_SELENIUM`, `RUN_CYPRESS`, `RUN_PERFORMANCE` | `RUN_ALL` |
| `SELENIUM_TARGET` | choice | `remote`, `local` | `remote` |
| `CYPRESS_TARGET` | choice | `local`, `remote` | `local` |
| `SELENIUM_SUITE` | choice | `regression`, `smoke` | `regression` |
| `PROJECT_DIR` | string | — | empty |

The defaults match each module's own default target, so `RUN_ALL` with nothing
changed exercises the real public demo through Selenium and the local harness
through Cypress — the most informative single run.

## Stages

| Stage | Does | On failure |
|-------|------|-----------|
| Resolve workspace | Locates the project directory | Fails the build; nothing else can proceed |
| Validate environment | Checks Java 21, Maven, Node, Cypress, JMeter, Chrome, Python | Fails the build with the missing tool named |
| Selenium | `scripts/run-selenium.sh` | Marks `UNSTABLE`, continues |
| Cypress | `scripts/run-cypress.sh` | Marks `UNSTABLE`, continues |
| JMeter | `scripts/run-jmeter.sh` | Marks `UNSTABLE`, continues |
| Collect reports | `junit`, `archiveArtifacts`, `publishHTML` | Fails if no test results exist at all |
| Summary (post/always) | Prints per-module status | — |

### Why UNSTABLE rather than FAILURE

```groovy
def status = sh(script: "./scripts/run-selenium.sh ...", returnStatus: true)
if (status != 0) {
    unstable("Selenium suite reported failures (exit ${status}).")
}
```

Using `returnStatus: true` keeps the shell's exit code instead of throwing, so
the stage can record the failure and let the pipeline continue. A Selenium
failure must not prevent Cypress and JMeter from running: you want all three
findings from one build, not the first one. The build still ends non-green, so
the failure is not hidden — it is `UNSTABLE`, which is distinct from both
success and abort.

### Skipped is not failed

Unselected modules are **skipped**, never failed:

```groovy
stage('Cypress') {
    when { expression { env.DO_CYPRESS == 'true' } }
    ...
}
```

`DO_CYPRESS` is computed once in the Resolve workspace stage from
`params.EXECUTION_MODE`, so every later stage agrees on one decision rather
than each re-deriving it.

With `EXECUTION_MODE=RUN_SELENIUM`, the Cypress and JMeter stages show grey
(skipped) in the stage view, and the final summary prints `SKIPPED` for them.
A `RUN_SELENIUM` build that passes shows green — which is correct, because
nothing that was asked for failed.

## The environment problem

This is the part of Module 4 that actually required work, and it is worth
explaining in the viva because it is invisible until it bites.

Jenkins installed through `brew services` runs under a macOS **LaunchAgent**,
which does not inherit your shell environment. No `~/.zshrc`, no `~/.zprofile`.
Its `PATH` is roughly `/usr/bin:/bin:/usr/sbin:/sbin`. So:

- `mvn` is not found — it lives in `/opt/homebrew/bin`
- `node`, `npx`, `jmeter` are not found, for the same reason
- `JAVA_HOME` is unset, so Maven picks the system Java, which is not 21

A pipeline that works perfectly from your terminal fails immediately under
Jenkins. The fix is to declare the environment explicitly:

```groovy
environment {
    JAVA_HOME = '/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home'
    PATH = "/opt/homebrew/opt/openjdk@21/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin"
    HARNESS_PORT = '8000'
    // Chrome cannot open a window from a background service.
    FORCE_HEADLESS = 'true'
}
```

`JAVA_HOME` is pinned *and* its `bin` is placed first on `PATH`, so neither
Maven nor a bare `java` call can pick up another JDK.

`FORCE_HEADLESS=true` is not an optimisation. A LaunchAgent has no window
server session, so a headed Chrome launch does not merely look wrong — it
fails to start. Headless is the only mode that works under a background
service.

`HARNESS_PORT=8000` is declared here so the value appears once. The `post`
block kills anything still bound to it, and `disableConcurrentBuilds()` stops
two builds contending for it.

### How this was verified before Jenkins could run it

Before the job could be created, the environment was reproduced directly: all
three modules were executed under `env -i` with nothing but the `PATH` and
`JAVA_HOME` the pipeline sets.

| Module | Result under Jenkins' environment |
|--------|----------------------------------|
| Selenium smoke, local | 5 passed, 0 failed |
| Cypress, local | 38 passed, 1 skipped |
| JMeter baseline | all samples passed, 0% errors |

That established that the hard part — tool resolution, Java version, headless
Chrome under a sessionless process — works, and build #2 later confirmed it
under Jenkins itself. The simulation and the real build agree: Selenium
reported 30 passed / 13 skipped on `remote` in both.

## Locating the project

Jenkins does not know where the project is. Three mechanisms, in order:

1. The `PROJECT_DIR` build parameter, if given
2. `$WORKSPACE`, if the job checked the project out from Git
3. `$JENKINS_HOME/ag-grid-project-dir.txt`, a one-line file holding the path

The third exists because this project runs from a local directory rather than a
Git checkout, and hard-coding `/Users/<name>/Documents/...` into the pipeline
would make it personal to one machine. If none of the three resolves to a
directory containing `scripts/run-all.sh`, the stage fails with a message
naming all three options.

## Reporting

Each browser stage publishes its own results from its own `post` block:

```groovy
post {
    always {
        dir("${env.PROJECT_ROOT}") {
            junit testResults: 'selenium/target/surefire-reports/*.xml',
                  allowEmptyResults: false,
                  skipPublishingChecks: true
        }
    }
}
```

Two separate `junit` steps rather than one combined call, so a stage that did
not run cannot drag down a stage that did. Jenkins merges both into a single
trend graph and a single test list regardless.

`allowEmptyResults: false` is deliberate. If no XML is produced, something went
wrong before the tests ran, and a build that reports success on zero tests is
worse than a failed one. That strictness is what caught the defect below.

`publishHTML` publishes the JMeter dashboards. It is wrapped in `try/catch`
with `allowMissing: true`, so neither a missing HTML Publisher plugin nor a
`RUN_SELENIUM` build that produced no performance report can fail a build whose
tests all passed.

### The report-path defect

Build #1 ran all 43 Selenium tests, passed every one of them, and then failed
the build:

```
ERROR: No test report files were found. Configuration error?
Finished: FAILURE
```

A Jenkins `post` block runs **outside** its stage's `dir()` wrapper. The tests
ran inside `dir("${env.PROJECT_ROOT}")`, but the `junit` step did not, so it
resolved `selenium/target/surefire-reports/*.xml` against `$WORKSPACE`. This
job runs from a local directory rather than an SCM checkout, so that workspace
is empty:

| Path | Contents after build #1 |
|------|------------------------|
| `<project>/selenium/target/surefire-reports/` | 3 XML files |
| `$JENKINS_HOME/workspace/AG-Grid-Quality-Analysis/` | empty |

With `allowEmptyResults: false`, finding nothing is an error. That failed the
Selenium stage *after* its tests had passed, which aborted the pipeline, so
Cypress and JMeter never ran and the summary printed `NOT RUN` for both.

The fix wraps each `junit` call in `dir("${env.PROJECT_ROOT}")`. Build #2
succeeded.

Three things make this worth presenting in the viva:

1. It was undetectable by reading. The Groovy is valid, the path is correct
   relative to the project, and the stage logic is sound. Only an actual build
   exposes which directory the step resolves against.
2. The build's own diagnosis was right: it printed *"This is an infrastructure
   or configuration problem, not a test failure"*, which is exactly what it
   was.
3. `allowEmptyResults: false` is what turned a silent nothing into a visible
   failure. Had it been `true`, build #1 would have reported SUCCESS while
   publishing zero test results.

Two small things that were actual bugs, caught on review:

- `archiveArtifacts` patterns must be on **one line**. Jenkins does not strip
  the whitespace from a wrapped Groovy string, so a multi-line pattern silently
  matches nothing.
- The summary closure was first written `String describe = { ... }`, which
  assigns a closure to a `String` and throws at runtime. It is `def describe`,
  and all four of its branches were exercised in a real Groovy shell before the
  file was finalised.

## Installing the job

1. Record the project path:
   ```bash
   $ echo "$HOME/Documents/STQA_MajorProject" > ~/.jenkins/ag-grid-project-dir.txt
   ```
2. Open <http://localhost:8080> and log in.
3. **New Item** → name `AG-Grid-Quality-Analysis` → **Pipeline** → OK.
4. Under **Pipeline**, set Definition to **Pipeline script**.
5. Paste the whole of `jenkins/Jenkinsfile`.
6. **Save**, then **Build Now** once to register the parameters.
7. From then on, **Build with Parameters**.

Required plugins, all in Jenkins' suggested set: Pipeline, JUnit, Timestamper,
HTML Publisher.

## Demonstration flow for the viva

1. Open <http://localhost:8080> → `AG-Grid-Quality-Analysis`.
2. **Build with Parameters**. Choose `EXECUTION_MODE=RUN_SELENIUM` and
   `SELENIUM_SUITE=smoke` — about 30 seconds, and it proves the mechanism.
3. Watch the stage view: Resolve workspace and Validate environment go green,
   Selenium runs, **Cypress and JMeter show grey** — point out that they are
   skipped, not failed, because they were not selected.
4. Open **Test Result** for the per-test list.
5. Rather than running `RUN_ALL` live (~7 minutes), open **build #2** from
   Build History and show its completed stage view, **Test Result** (82 tests)
   and archived artefacts.

Step 3 is the one to dwell on. "Unselected modules are skipped, not failed" is
an explicit requirement, and the grey stages are the visible proof.

If asked what went wrong during development, use build #1: see "The
report-path defect". A defect found by running, diagnosed, fixed and re-run is
better evidence of a working pipeline than a first build that happened to pass.

## What is honestly incomplete

The pipeline itself is complete and verified by build #2. Two limits are worth
stating plainly rather than leaving for someone to find:

1. **The job is not version-controlled.** Its definition is `Pipeline script`,
   a copy pasted into the job's own configuration, not `Pipeline script from
   SCM`. Editing `jenkins/Jenkinsfile` therefore does *not* change what Jenkins
   runs until the file is pasted in again — which is precisely the step that
   build #2 required. This project is not a Git repository, so SCM definition
   was not available.
2. **No build trigger is configured.** Builds are started by hand. There is no
   SCM polling, no webhook and no timer, because there is no repository for
   Jenkins to watch.

Neither affects the deliverable, but both are the first things a next
iteration would change — see `FUTURE_SCOPE.md`.
