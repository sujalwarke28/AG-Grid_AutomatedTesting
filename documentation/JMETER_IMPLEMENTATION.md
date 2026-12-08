# JMeter implementation

Module 3. Performance testing of the HTTP layer beneath the grid.

## Read this first: what is and is not measured

**JMeter measures HTTP response time. It does not measure AG Grid.**

JMeter sends HTTP requests and times the responses. It does not run a browser,
does not execute JavaScript, and does not render anything. So it cannot tell
you how long AG Grid takes to sort 1,000 rows, build its virtualised row
window, or repaint after a filter. All of that happens in the browser, after
the HTTP response JMeter timed has already arrived.

| Layer | Measured by | Numbers in this project |
|-------|-------------|-------------------------|
| HTTP request/response | JMeter | 2.2–5.2 ms mean |
| Browser parse, grid render, sort, filter | Not measured | — |
| End-to-end user-perceived time | Partly, via Selenium durations | Suite durations only |

The closest thing this project has to a browser-side figure is the Selenium
suite's per-test duration — for example `keyColumnsHaveValuesInEveryRenderedRow`
at 3,567 ms, which includes scroll-and-read of a virtualised grid. That is a
test duration, not a performance measurement, and it is not presented as one.

## Read this second: the target is localhost, by decision

**No load is sent to `ag-grid.com`.** Pointing a 50-thread load test at
somebody else's public website is not ours to do, regardless of how brief it
would be. It would consume their bandwidth without consent and is
indistinguishable from a small denial-of-service attempt.

Load therefore goes to `local-app/`, a small Python server in this project
serving the same AG Grid build and a deterministic 1,000-row dataset.

The consequence, stated plainly wherever the numbers appear:

> These latencies describe a single-process Python server on one MacBook Air.
> They are **not** AG Grid's production performance, and they are not a
> benchmark of any real deployment.

That caveat is printed in `reports/jmeter/performance-summary.txt`, in
`README.md`, and here. What the numbers *are* good for is comparison between
the four scenarios on the same machine — which is what a load test is actually
for, and which is where the project's one genuine performance finding came
from.

## Running it

*Where:* project root.

```bash
$ ./scripts/run-jmeter.sh                  # all four scenarios
$ ./scripts/run-jmeter.sh baseline         # one scenario
$ ./scripts/run-jmeter.sh moderate concurrent
```

The script starts the harness, runs each scenario, writes `.jtl` files and HTML
dashboards, runs the summariser, and exits non-zero if any scenario reported
errors.

## Scenarios

Defined in `scripts/run-jmeter.sh` as `name:threads:rampup:duration:throughput`:

```
baseline:1:1:30:120
low:5:5:45:120
moderate:20:10:60:120
concurrent:50:10:45:120
```

| Scenario | Threads | Ramp-up | Duration | Purpose |
|----------|--------:|--------:|---------:|---------|
| baseline | 1 | 1 s | 30 s | Uncontended reference |
| low | 5 | 5 s | 45 s | Light concurrency |
| moderate | 20 | 10 s | 60 s | Sustained concurrency |
| concurrent | 50 | 10 s | 45 s | Controlled burst |

Ramp-up is not cosmetic: starting 50 threads simultaneously measures the
server's accept backlog, not its steady-state behaviour.

**Every scenario is paced** by a ConstantThroughputTimer at 120 requests per
minute per thread. There is a comment in the script saying a throughput of `0`
must never be passed, because that cost three rounds of debugging — see below.

## The test plan

`jmeter/test-plans/ag-grid-api-load.jmx`. Fully parameterised, nothing
hard-coded:

```
${__P(threads,1)}  ${__P(rampup,1)}  ${__P(duration,30)}
${__P(host,127.0.0.1)}  ${__P(port,8000)}  ${__P(throughput,120)}
${__P(csvfile,...)}
```

So one plan serves every scenario:

```bash
$ jmeter -n -t jmeter/test-plans/ag-grid-api-load.jmx \
    -Jthreads=20 -Jrampup=10 -Jduration=60 -Jthroughput=120 \
    -l jmeter/results/moderate.jtl -e -o reports/jmeter/moderate
```

Three samplers per thread iteration:

| # | Sampler | Represents |
|---|---------|-----------|
| 1 | GET page shell | Static asset delivery |
| 2 | GET rows (filter + sort + page) | The query a grid interaction triggers |
| 3 | GET summary (full scan) | A deliberately heavier aggregate |

Sampler 2 takes its filter, sort and page values from
`jmeter/test-data/query-mix.csv` via a CSV Data Set. Without that, every thread
would request identical data and any caching — in the server or the OS — would
flatter the result. Sampler 3 carries a JSONPath assertion on `$.total` with
the pattern `^[0-9]+$`.

The thread group uses `continue_forever=false` with `loops=-1`, which is
JMeter's encoding for "loop until the scheduler's duration expires".

## Three defects found, and what each taught

### 1. Zero samples, three times over

Early runs completed successfully and collected **nothing**. No error, no
samples, exit code 0.

Two causes were found and fixed first — a mis-encoded loop controller, and a
CSV path resolved relative to the wrong directory — and the run still produced
zero samples. The third cause was found by bisecting the `.jmx`, removing one
element at a time: the **ConstantThroughputTimer was set to 0**. A throughput
of zero means "zero requests per minute", so JMeter dutifully waited out the
whole duration, sent nothing, and reported success.

That is the most instructive failure in the module. A tool reporting success
while doing nothing is worse than a crash, and the only thing that found it was
narrowing the configuration until the behaviour changed.

### 2. A 33% error rate at one thread — my assertion was wrong

The baseline scenario reported a third of its samples failing. The assertion
read `$.total == 1000`, but sampler 2's requests **filter by country**, so the
correct total varies by row. The grid and the server were both right; the
assertion encoded an assumption that was false by construction. Changed to the
regex `^[0-9]+$`, which checks the field's shape without asserting a value the
request does not determine.

### 3. A 34% error rate at 20 threads — a real finding

`moderate` reported `SocketException: Connection reset` on about a third of its
samples. This one was genuine, and it was in the harness server, not in JMeter:

```python
protocol_version = "HTTP/1.1"   # the stdlib base class defaults to HTTP/1.0
request_queue_size = 128        # the stdlib default of 5 overflowed at 20 threads
```

Python's `HTTPServer` defaults to a listen backlog of **5**. With 20 concurrent
threads connecting, the kernel's accept queue overflowed and excess connections
were reset. Separately, `BaseHTTPRequestHandler` defaults to HTTP/1.0, so every
request opened a fresh TCP connection — multiplying the connection rate for no
benefit.

Both fixed, errors went to **0.00%** across all four scenarios.

This is the project's one real performance finding, and it is a good one for
the viva because it is the shape most performance defects actually take: the
bottleneck was not the application logic but a connection-handling default
nobody had looked at, and it was invisible at 1 and 5 threads. Only
concurrency exposed it — which is the entire argument for load testing.

## Results

From `reports/jmeter/performance-summary.txt`. All times in milliseconds.

| Scenario | Samples | Err% | Min | Mean | Median | p90 | p95 | p99 | Max | Req/s |
|----------|--------:|-----:|----:|-----:|-------:|----:|----:|----:|----:|------:|
| baseline | 60 | 0.00 | 1 | 3.1 | 3.0 | 4.0 | 5.0 | 13.0 | 13 | 2.0 |
| low | 430 | 0.00 | 0 | 2.2 | 2.0 | 4.0 | 5.0 | 6.0 | 10 | 9.7 |
| moderate | 2,210 | 0.00 | 0 | 5.2 | 5.0 | 10.0 | 12.0 | 13.0 | 16 | 37.1 |
| concurrent | 4,035 | 0.00 | 0 | 2.7 | 2.0 | 5.0 | 6.0 | 8.0 | 15 | 89.7 |

### Reading these honestly

The obvious question is why `moderate` (20 threads, 5.2 ms mean) is *slower*
than `concurrent` (50 threads, 2.7 ms mean). An answer of "it scales
beautifully" would be wrong.

The scenarios are paced, not saturating. Each thread is limited to 120
requests per minute, so neither run approaches the server's capacity — 37 and
90 requests per second against a server that handles these in single-digit
milliseconds. At that load, the dominant variable is not thread count but what
else the laptop was doing, and `moderate` also runs longest at 60 seconds, so
it spans more of whatever background activity occurred.

The correct conclusion is narrow and defensible: **the harness serves all four
scenarios with no errors and single-digit-millisecond latency, and the four
runs are not separated enough to establish a scaling curve.** Establishing one
would mean removing the pacing and increasing load until errors appear, which
would measure the Python harness's capacity — a number of no interest, since
the harness is scaffolding rather than a production server.

The per-request breakdown is the more useful detail: in three of the four
scenarios sampler 1 (page shell) is the slowest and sampler 2 (filtered rows)
the fastest, which is the right way round — the shell is the largest payload,
and the row query returns a single page. In `low` the three are within 0.3 ms
of each other, which is to say indistinguishable at that load.

## Outputs

| Output | Path |
|--------|------|
| Raw results | `jmeter/results/<scenario>.jtl` |
| HTML dashboard | `reports/jmeter/<scenario>/index.html` |
| Cross-scenario summary | `reports/jmeter/performance-summary.txt` and `.json` |

`jmeter/summarise.py` reads the `.jtl` files and computes min, mean, median,
p90, p95, p99, throughput and error rate per scenario and per request. It uses
only the Python standard library.

The percentiles matter more than the means. A 2.7 ms mean with a 15 ms max says
something a mean alone does not, and p95 is the figure a service-level
objective would actually be written against.

## About the JMeter warnings

Every JMeter run prints several lines like:

```
WARN StatusConsoleListener The use of package scanning to locate plugins is deprecated
WARNING: package sun.awt.X11 not in java.desktop
```

These are normal on a modern JDK and do not affect results. They are mentioned
here so they are not mistaken for failures during a demo.
