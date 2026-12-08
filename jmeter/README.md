# JMeter performance module

## What is measured, and what is not

This module measures the **local AG Grid harness** in `local-app/`, over HTTP,
on this machine. Two limits follow from that, and both matter when reading any
number this module produces.

**1. No load is generated against ag-grid.com.**

The application under test for the functional modules is AG Grid's public demo
page. It is not load-tested here, and that is a deliberate decision rather than
an oversight:

- It is a third party's production website. Generating concurrent traffic
  against infrastructure we neither own nor have permission to test is not
  something a testing project should do, whatever the volume. `robots.txt`
  permits crawling; it does not authorise load testing.
- The page is served through a CDN (`cache-control: s-maxage=86400`). Requests
  would mostly be answered from an edge cache, so the figures would describe
  the CDN rather than the application.
- The demo bundles its 1000 rows into its JavaScript. There is no data API
  behind it to measure.

The project brief anticipates exactly this and asks for a controlled local
endpoint instead, documented as such. That is what `local-app/` is.

**2. These are HTTP figures, not user-perceived figures.**

JMeter measures the time between sending a request and receiving a response.
It does not run JavaScript, does not build a DOM and does not render anything.
For a data grid that is a serious limitation: most of what a user waits for is
the browser parsing the payload, constructing the grid and painting rows, and
none of it appears here.

| Question                                      | Measured by           |
|-----------------------------------------------|-----------------------|
| How fast does the server answer?              | JMeter (this module)  |
| How fast does the grid become usable?         | Not measured          |
| Does the grid behave correctly under use?     | Selenium and Cypress  |

A truthful reading of a 5 ms mean here is "the endpoint replied in 5 ms", not
"the grid loads in 5 ms".

## Scenarios

All four are defined in `scripts/run-jmeter.sh` and share one parameterised
plan, `test-plans/ag-grid-api-load.jmx`.

| Scenario     | Threads | Ramp-up | Duration | Pacing (req/min/thread) |
|--------------|---------|---------|----------|-------------------------|
| `baseline`   | 1       | 1 s     | 30 s     | 120                     |
| `low`        | 5       | 5 s     | 45 s     | 120                     |
| `moderate`   | 20      | 10 s    | 60 s     | 120                     |
| `concurrent` | 50      | 10 s    | 45 s     | 120                     |

Every scenario is paced. An unthrottled single thread drove roughly 5,000
requests/second at this endpoint during development, which measures how fast a
laptop can saturate itself rather than how the endpoint performs.

> **Never pass `throughput=0`.** JMeter's `ConstantThroughputTimer` reads a
> zero target as "hold every sample back": the run finishes immediately having
> recorded nothing, and logs no error explaining why. Use a large number for
> effectively unthrottled load.

Each iteration issues three requests: the static page shell, a
filter-sort-page data query, and a full-dataset aggregate. The query varies per
iteration from `test-data/query-mix.csv`, so the server is not simply serving
one warm path.

## Running

```bash
./scripts/run-jmeter.sh                    # all four scenarios
./scripts/run-jmeter.sh baseline moderate  # a subset
```

The script starts the harness if it is not already running, stops it afterwards
if it started it, and then writes the comparison summary.

## Outputs

| Path                                      | What it is                          |
|-------------------------------------------|-------------------------------------|
| `jmeter/results/<scenario>.jtl`           | raw samples, one row per request    |
| `jmeter/results/<scenario>.log`           | JMeter's own run log                |
| `reports/jmeter/<scenario>/index.html`    | JMeter's HTML dashboard             |
| `reports/jmeter/performance-summary.txt`  | all scenarios side by side          |
| `reports/jmeter/performance-summary.json` | the same, machine readable          |

`summarise.py` computes min, mean, median, 90th, 95th and 99th percentiles,
throughput and error percentage from the raw `.jtl` files, because JMeter's own
dashboard reports each scenario in isolation and the interesting question is
how they compare.

## A finding from building this

The first complete run reported a 34% error rate at 20 threads. The errors were
`java.net.SocketException`, not HTTP error codes, and two defects in the
harness server caused them:

1. `HTTPServer.request_queue_size` defaults to 5. Twenty simultaneous
   connections overflowed the accept backlog and the kernel refused the rest.
2. `BaseHTTPRequestHandler.protocol_version` defaults to `HTTP/1.0`, which
   closes the socket after every response. Under load that became constant
   connection churn.

Raising the backlog to 128 and switching to HTTP/1.1 keep-alive took the error
rate to 0% in every scenario. It is worth stating plainly what that episode
shows: the first bottleneck a load test finds is often in the test environment
rather than in the application, and reporting those errors as an application
defect would have been wrong.
