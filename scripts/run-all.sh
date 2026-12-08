#!/usr/bin/env bash
#
# Runs every module and reports one combined verdict.
#
#   ./scripts/run-all.sh                     Selenium (remote) + Cypress (local) + JMeter
#   ./scripts/run-all.sh --target local      run both browser suites against the harness
#
# Every module runs even if an earlier one fails, so one broken suite does not
# hide the results of the others. The script exits non-zero if any module failed.
#
set -uo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-common.sh"

SELENIUM_TARGET="remote"
CYPRESS_TARGET="local"

while [ $# -gt 0 ]; do
    case "$1" in
        --target) SELENIUM_TARGET="$2"; CYPRESS_TARGET="$2"; shift 2 ;;
        -h|--help) sed -n '2,9p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "Unknown argument '$1'"; exit 2 ;;
    esac
done

declare -a NAMES=() STATUSES=()

run_module() {
    local name="$1"; shift
    step "MODULE: ${name}"
    "$@"
    local status=$?
    NAMES+=("$name")
    STATUSES+=("$status")
    return 0
}

run_module "Selenium" "$REPO_ROOT/scripts/run-selenium.sh" --target "$SELENIUM_TARGET"
run_module "Cypress"  "$REPO_ROOT/scripts/run-cypress.sh"  --target "$CYPRESS_TARGET"
run_module "JMeter"   "$REPO_ROOT/scripts/run-jmeter.sh"

step "COMBINED RESULT"
failures=0
for i in "${!NAMES[@]}"; do
    if [ "${STATUSES[$i]}" -eq 0 ]; then
        ok "${NAMES[$i]}: PASSED"
    else
        fail "${NAMES[$i]}: FAILED (exit ${STATUSES[$i]})"
        failures=$((failures + 1))
    fi
done

printf '\n'
if [ "$failures" -eq 0 ]; then
    ok "All ${#NAMES[@]} modules passed."
    exit 0
fi
fail "${failures} of ${#NAMES[@]} modules failed."
exit 1
