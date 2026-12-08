#!/usr/bin/env bash
#
# Runs the JMeter performance scenarios against the local AG Grid harness.
#
#   ./scripts/run-jmeter.sh                 all four scenarios
#   ./scripts/run-jmeter.sh baseline        one scenario
#   ./scripts/run-jmeter.sh baseline low    several
#
# WHAT IS BEING MEASURED
#   The local harness in local-app/, and nothing else. No load is ever
#   generated against ag-grid.com: see jmeter/README.md for the reasoning.
#   These figures describe a single-process Python server on this laptop and
#   say nothing about AG Grid's production infrastructure.
#
#   They are also HTTP-level figures. They do not include the time the browser
#   spends building the grid, which is the part a user actually waits for.
#
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-common.sh"

RESULTS_DIR="$REPO_ROOT/jmeter/results"
REPORTS_DIR="$REPO_ROOT/reports/jmeter"
PLAN="$REPO_ROOT/jmeter/test-plans/ag-grid-api-load.jmx"

# ---------------------------------------------------------------- scenarios
#
# name       threads  ramp-up(s)  duration(s)  throughput(requests/min/thread)
#
# baseline    one user, paced: the response time with no contention at all.
# low         a handful of users: does that baseline hold?
# moderate    enough concurrency to make the server queue work.
# concurrent  the highest concurrency this project runs, still paced.
#
# Every scenario is throttled. Two reasons:
#
#   1. The project calls for *controlled* concurrent-request testing. An
#      unthrottled single thread drove roughly 5,000 requests/second at this
#      endpoint during development and produced connection errors; that
#      measures how fast a laptop can saturate itself, not how the endpoint
#      performs.
#   2. ConstantThroughputTimer must never be given 0. JMeter treats a zero
#      target as "never release a sample", and the run finishes with no
#      samples at all -- silently, since no error is logged. Use a large
#      number for "effectively unthrottled", never 0.
#
declare -a SCENARIOS=(
    "baseline:1:1:30:120"
    "low:5:5:45:120"
    "moderate:20:10:60:120"
    "concurrent:50:10:45:120"
)

scenario_spec() {
    local wanted="$1" entry
    for entry in "${SCENARIOS[@]}"; do
        if [ "${entry%%:*}" = "$wanted" ]; then printf '%s' "$entry"; return 0; fi
    done
    return 1
}

run_scenario() {
    local spec name threads rampup duration throughput
    spec="$1"
    IFS=':' read -r name threads rampup duration throughput <<< "$spec"

    local jtl="$RESULTS_DIR/${name}.jtl"
    local log="$RESULTS_DIR/${name}.log"
    local html="$REPORTS_DIR/${name}"

    step "Scenario '${name}': ${threads} threads, ${rampup}s ramp-up, ${duration}s, throughput=${throughput}"

    # JMeter refuses to write into a non-empty report directory, and a stale
    # .jtl would silently be appended to and corrupt the statistics.
    rm -rf "$html" "$jtl" "$log"
    mkdir -p "$RESULTS_DIR" "$REPORTS_DIR"

    jmeter -n \
        -t "$PLAN" \
        -l "$jtl" \
        -j "$log" \
        -e -o "$html" \
        -Jscenario="$name" \
        -Jthreads="$threads" \
        -Jrampup="$rampup" \
        -Jduration="$duration" \
        -Jthroughput="$throughput" \
        -Jcsvfile="$REPO_ROOT/jmeter/test-data/query-mix.csv" \
        -Jhost=127.0.0.1 \
        -Jport="$HARNESS_PORT" \
        -Jjmeter.reportgenerator.overall_granularity=1000 \
        2>&1 | grep -vE '^(WARN|WARNING:|openjdk|Picked up)' | sed 's/^/        /'

    if [ ! -s "$jtl" ]; then
        fail "Scenario '${name}' produced no results file."
        return 1
    fi
    ok "Scenario '${name}' complete -> ${jtl}"
}

main() {
    setup_java || exit 1
    require_command jmeter "Install it with: brew install jmeter" || exit 1
    require_command python3 "Python 3 is required to serve the local harness." || exit 1

    local requested=("$@")
    if [ ${#requested[@]} -eq 0 ]; then
        requested=()
        for entry in "${SCENARIOS[@]}"; do requested+=("${entry%%:*}"); done
    fi

    # Validate every name before running anything, so a typo in the fourth
    # argument does not surface three scenarios later.
    local name spec
    for name in "${requested[@]}"; do
        if ! scenario_spec "$name" >/dev/null; then
            fail "Unknown scenario '${name}'. Known: baseline low moderate concurrent"
            exit 2
        fi
    done

    start_harness || exit 1
    trap stop_harness EXIT

    local failures=0
    for name in "${requested[@]}"; do
        spec="$(scenario_spec "$name")"
        run_scenario "$spec" || failures=$((failures + 1))
    done

    step "Summarising"
    python3 "$REPO_ROOT/jmeter/summarise.py" || failures=$((failures + 1))

    if [ "$failures" -gt 0 ]; then
        fail "$failures scenario(s) did not complete."
        exit 1
    fi
    ok "All requested scenarios completed."
}

main "$@"
