#!/usr/bin/env bash
#
# Runs the Selenium suite.
#
#   ./scripts/run-selenium.sh                       remote target, regression, headless
#   ./scripts/run-selenium.sh --target local        the local harness
#   ./scripts/run-selenium.sh --suite smoke         the smoke suite
#   ./scripts/run-selenium.sh --headed              watch it run
#
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-common.sh"

TARGET="remote"
SUITE="regression"
HEADLESS="true"

while [ $# -gt 0 ]; do
    case "$1" in
        --target)   TARGET="$2"; shift 2 ;;
        --suite)    SUITE="$2"; shift 2 ;;
        --headed)   HEADLESS="false"; shift ;;
        --headless) HEADLESS="true"; shift ;;
        -h|--help)
            sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
            exit 0 ;;
        *) fail "Unknown argument '$1'"; exit 2 ;;
    esac
done

case "$TARGET" in
    remote|local) ;;
    *) fail "Unknown target '$TARGET'. Use 'remote' or 'local'."; exit 2 ;;
esac

main() {
    setup_java || exit 1
    require_command mvn "Install it with: brew install maven" || exit 1

    step "Selenium: target=${TARGET} suite=${SUITE} headless=${HEADLESS}"

    # The local target needs the harness; the remote target needs the internet.
    if [ "$TARGET" = "local" ]; then
        require_command python3 "Python 3 serves the local harness." || exit 1
        start_harness || exit 1
        trap stop_harness EXIT
    else
        if ! curl -fsS --max-time 15 -o /dev/null https://www.ag-grid.com/example/; then
            fail "Cannot reach https://www.ag-grid.com/example/ -- the remote target needs network access."
            fail "Run against the local harness instead: ./scripts/run-selenium.sh --target local"
            exit 1
        fi
        info "Remote target is reachable"
    fi

    mkdir -p "$REPO_ROOT/reports/selenium"

    # The exit status is passed straight through. A failing test must fail the
    # script, so Jenkins and a human see the same verdict.
    cd "$REPO_ROOT/selenium"
    set +e
    mvn test \
        -Dtarget="$TARGET" \
        -Dbrowser.headless="$HEADLESS" \
        -Dsuite="src/test/resources/suites/${SUITE}.xml"
    local status=$?
    set -e

    if [ -f "$REPO_ROOT/reports/selenium/execution-summary.txt" ]; then
        step "Summary"
        sed -n '1,12p' "$REPO_ROOT/reports/selenium/execution-summary.txt" | sed 's/^/    /'
    fi

    if [ $status -eq 0 ]; then
        ok "Selenium suite passed."
    else
        fail "Selenium suite reported failures (exit ${status})."
    fi
    return $status
}

main
