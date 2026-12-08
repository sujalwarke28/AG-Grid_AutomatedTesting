# Setup and configuration

A step-by-step guide to getting this project running on a Mac with Apple
Silicon (M1/M2/M3), starting from nothing installed.

Read the whole of a step before typing anything in it.

## Conventions used here

- **Terminal** means the macOS Terminal app, or the terminal inside VS Code.
- A line beginning `$` is a command you type. Do not type the `$`.
- *Where to run it* is stated for every command. Where it says
  "project root", that is the folder containing `README.md`.
- Expected output is shown so you can tell success from failure. Version
  numbers will differ; the shape of the output is what matters.

Throughout, `PROJECT` means:

```
/Users/<your-username>/Documents/STQA_MajorProject
```

---

## What you need, and whether you need it

| Software | Status | Why this project needs it |
|----------|--------|---------------------------|
| Homebrew | **Mandatory** | Installs everything else |
| Java JDK 21 | **Mandatory** | Selenium and TestNG are Java; JMeter and Jenkins run on the JVM |
| Apache Maven | **Mandatory** | Fetches the Java dependencies and runs the Selenium suite |
| Google Chrome | **Mandatory** | The browser both automation suites drive |
| Node.js and npm | **Mandatory** | Cypress is a Node application |
| Cypress | **Mandatory** | Module 2 |
| Python 3 | **Mandatory** | Serves the local harness; ships with macOS |
| Apache JMeter | **Mandatory** | Module 3 |
| Jenkins LTS | **Mandatory** | Module 4 |
| Git | Recommended | Version control |
| Groovy | Optional | Only to syntax-check the Jenkinsfile offline |

**ChromeDriver is deliberately absent.** Selenium 4 includes Selenium Manager,
which downloads a driver matching your Chrome automatically the first time you
run a test. Installing a driver by hand is the single most common cause of
"session not created: version mismatch", so do not do it.

### Disk space

Budget roughly **1.5 GB**:

| Item | Size |
|------|------|
| JDK 21 | ~330 MB |
| Maven dependencies in `~/.m2` | ~260 MB |
| Cypress binary in `~/Library/Caches/Cypress` | ~525 MB |
| JMeter | ~150 MB |
| Jenkins | ~110 MB |
| Node modules | ~45 MB |

Check what you have before you start:

```bash
$ df -h /System/Volumes/Data
```

Look at the `Avail` column. If it is under about 2 GB, free some space first.
Safe things to clear, all of which regenerate on demand:

```bash
$ python3 -m pip cache purge
$ npm cache clean --force
$ brew cleanup --prune=all
```

Do **not** delete `~/Library/Caches/com.microsoft.VSCode*.ShipIt` while VS Code
is updating itself: that is a live download, and removing it mid-update can
leave the editor broken.

---

## Step 1 — Homebrew

**What it is.** The package manager for macOS. It installs developer tools and
puts them somewhere your shell can find.

**Check whether you already have it:**

```bash
$ brew --version
```

Expected:

```
Homebrew 4.x.x
```

If you instead see `zsh: command not found: brew`, install it:

```bash
$ /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

The installer asks for your Mac password. It does not echo as you type; that
is normal.

On Apple Silicon, Homebrew installs to `/opt/homebrew`. The installer prints
two commands at the end telling you to add it to your PATH. **Run them** —
otherwise nothing you install afterwards will be found.

**Verify:**

```bash
$ brew --version
$ which brew
```

Expected:

```
Homebrew 4.x.x
/opt/homebrew/bin/brew
```

If `which brew` prints `/usr/local/bin/brew`, you have the Intel location,
which means Homebrew is running under Rosetta and will install the wrong
architecture. Uninstall and reinstall in a native terminal.

---

## Step 2 — Java 21

**What it is.** The Java Development Kit: the compiler and runtime.

**Why 21.** Selenium 4 requires Java 11 or later; this project is built and
tested against 21, which is a long-term-support release.

**Check what you have:**

```bash
$ /usr/libexec/java_home -V
```

This lists every JDK on the machine. You are looking for one whose version
starts with `21`.

**Install it:**

```bash
$ brew install openjdk@21
```

Takes a few minutes. Expect a lot of output ending in a beer glass emoji.

**Verify:**

```bash
$ /opt/homebrew/opt/openjdk@21/bin/java -version
```

Expected:

```
openjdk version "21.0.x" ...
OpenJDK Runtime Environment Homebrew (build 21.0.x)
OpenJDK 64-Bit Server VM Homebrew (build 21.0.x, mixed mode, sharing)
```

### About JAVA_HOME

`openjdk@21` is "keg-only": Homebrew does not put it on your PATH, because
replacing the system Java can break other software.

**You do not need to change your shell configuration for this project.** Every
script sets `JAVA_HOME` for itself, in `scripts/lib-common.sh`:

```bash
JAVA_HOME=/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home
```

That is deliberate. It means the project works the same way whether you run it
from a terminal, from VS Code or from Jenkins, and it never fights with
whatever Java you use for other coursework.

If you *want* Java 21 as your default anyway, add this to `~/.zshrc`:

```bash
export JAVA_HOME="/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"
export PATH="$JAVA_HOME/bin:$PATH"
```

Then `source ~/.zshrc`. This is **optional**.

**Common problems**

| Symptom | Cause | Fix |
|---------|-------|-----|
| `java -version` shows 17 or 1.8 | The system Java is first on your PATH | Expected, and harmless. The scripts override it. |
| `UnsupportedClassVersionError` | Compiled with 21, run on an older JVM | Check `echo $JAVA_HOME` points at 21 |
| `JAVA_HOME is not defined correctly` | Path points at the wrong folder | It must end in `/Contents/Home` |

---

## Step 3 — Maven

**What it is.** The build tool. It reads `selenium/pom.xml`, downloads the
libraries listed there, compiles the code and runs the tests.

```bash
$ brew install maven
```

**Verify:**

```bash
$ mvn -v
```

Expected:

```
Apache Maven 3.9.x
Maven home: /opt/homebrew/Cellar/maven/...
Java version: ..., vendor: Homebrew
```

Do not worry if the Java version Maven reports is not 21. The project scripts
set `JAVA_HOME` before calling Maven.

**Common problems**

| Symptom | Fix |
|---------|-----|
| `Could not resolve dependencies` | You are offline. The first build must have internet access. |
| `Cannot access central in offline mode` | Drop `-o` from the command, or run once online |
| Downloads are very slow | Normal on the first run: about 260 MB of libraries |

---

## Step 4 — Google Chrome

**What it is.** The browser both automation suites drive.

Check for `/Applications/Google Chrome.app`. If it is missing:

```bash
$ brew install --cask google-chrome
```

**Verify:**

```bash
$ "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --version
```

Expected:

```
Google Chrome 1xx.x.xxxx.xx
```

Note the major version. If a Selenium run ever complains about a driver
mismatch, it is almost always because Chrome updated itself; see
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

---

## Step 5 — Node.js and npm

**What they are.** Node.js runs JavaScript outside a browser. npm is its
package manager. Cypress needs both.

```bash
$ brew install node
```

**Verify:**

```bash
$ node -v
$ npm -v
```

Expected something like `v22.x.x` or newer, and `10.x.x` or newer.

---

## Step 6 — Cypress

**What it is.** A browser testing tool that runs inside the page, rather than
driving the browser from outside as Selenium does.

Cypress is installed as a project dependency, not globally, so the version is
pinned in `cypress/package.json` and everyone gets the same one.

*Where:* `PROJECT/cypress`

```bash
$ cd ~/Documents/STQA_MajorProject/cypress
$ npm install
```

This downloads about 525 MB on the first run — mostly the Cypress binary,
which is cached in `~/Library/Caches/Cypress` and reused afterwards.

**Verify:**

```bash
$ npx cypress --version
```

Expected:

```
Cypress package version: 16.x.x
Cypress binary version: 16.x.x
```

**Common problems**

| Symptom | Cause | Fix |
|---------|-------|-----|
| `Cypress verification timed out` | Slow first unpack | Run `npx cypress verify` again |
| `ENOSPC` / no space left | Disk full | Free space, then `npm install` again |
| Cypress opens Electron, not Chrome | No `--browser` flag | The project scripts always pass `--browser chrome` |

---

## Step 7 — Python 3

**What it is.** Serves the local AG Grid harness and summarises JMeter results.

macOS includes Python 3, and Homebrew may have installed a newer one.

**Verify:**

```bash
$ python3 --version
```

Expected `Python 3.9` or newer. The project uses only the standard library, so
there is nothing to `pip install`.

---

## Step 8 — Apache JMeter

**What it is.** A load testing tool. It sends HTTP requests and measures how
long the responses take.

```bash
$ brew install jmeter
```

**Verify:**

```bash
$ jmeter --version
```

Expected a banner containing `5.6.x`.

You will also see several lines like:

```
WARN StatusConsoleListener The use of package scanning to locate plugins is deprecated
```

and possibly `WARNING: package sun.awt.X11 not in java.desktop`. **These are
normal** on a modern JDK and do not affect the results.

---

## Step 9 — Jenkins

**What it is.** An automation server. For this project it is the control panel:
you choose which suites to run, press a button, and read the reports.

```bash
$ brew install jenkins-lts
$ brew services start jenkins-lts
```

`brew services` registers Jenkins as a background service that starts when you
log in.

**Verify:** open <http://localhost:8080> in a browser.

On a brand new installation Jenkins shows "Unlock Jenkins" and asks for a
password:

```bash
$ cat ~/.jenkins/secrets/initialAdminPassword
```

Paste that in, choose **Install suggested plugins**, and create your admin
user. Keep the username and password: you will need them for the viva.

The project's pipeline needs these plugins, all of which are in the suggested
set:

- Pipeline (`workflow-aggregator`)
- JUnit
- Timestamper
- HTML Publisher

Check them under **Manage Jenkins → Plugins → Installed**.

**Install the project's job:**

```bash
$ echo "$HOME/Documents/STQA_MajorProject" > ~/.jenkins/ag-grid-project-dir.txt
$ mkdir -p ~/.jenkins/jobs/AG-Grid-Quality-Analysis
```

Then in the Jenkins UI:

1. **New Item** → name it `AG-Grid-Quality-Analysis` → **Pipeline** → OK.
2. Scroll to **Pipeline**, set Definition to **Pipeline script**.
3. Paste the whole contents of `jenkins/Jenkinsfile`.
4. **Save**.

The first build populates the parameters. Run it once, then use **Build with
Parameters** from then on.

See [JENKINS_IMPLEMENTATION.md](JENKINS_IMPLEMENTATION.md) for why the pipeline
sets `PATH` and `JAVA_HOME` explicitly and forces headless Chrome — all three
are necessary, and none of them is obvious.

---

## Step 10 — Check the whole thing works

*Where:* project root.

Start with the fastest check:

```bash
$ ./scripts/run-selenium.sh --target local --suite smoke
```

Expected, after about 20 seconds:

```
[ok]    Harness is up (pid ...)
...
    Total   : 5
    Passed  : 5
    Failed  : 0
    Skipped : 0
[ok]    Selenium suite passed.
```

Then Cypress:

```bash
$ ./scripts/run-cypress.sh --target local
```

Expected: `All specs passed!` with 38 passing and 1 skipped.

Then performance:

```bash
$ ./scripts/run-jmeter.sh baseline
```

Expected a summary table with `0.00` in the `Err%` column.

Finally, everything:

```bash
$ ./scripts/run-all.sh
```

---

## Where configuration lives

| File | Controls |
|------|----------|
| `config/remote.properties` | URL, waits, column ids and feature flags for the public demo |
| `config/local.properties` | The same for the local harness |
| `cypress/cypress.config.js` | Cypress targets, timeouts, reporters |
| `scripts/run-jmeter.sh` | The four load scenarios |
| `jenkins/Jenkinsfile` | Pipeline stages and parameters |

Any property can be overridden per run without editing a file:

```bash
$ cd selenium
$ mvn test -Dtarget=local -Dbrowser.headless=false -Dwait.explicit.timeout=40
```

---

## Uninstalling

```bash
$ brew services stop jenkins-lts
$ brew uninstall jenkins-lts jmeter maven openjdk@21 groovy
$ rm -rf ~/.m2 ~/Library/Caches/Cypress ~/.jenkins
```

The last command deletes all Jenkins history, including other jobs. Check what
is in `~/.jenkins/jobs/` before running it.
