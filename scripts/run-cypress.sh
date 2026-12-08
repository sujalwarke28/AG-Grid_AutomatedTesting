#!/usr/bin/env bash
#
# Runs the Cypress suite.
#
#   ./scripts/run-cypress.sh                   local harness, headless Chrome
#   ./scripts/run-cypress.sh --target remote   AG Grid's public demo
#   ./scripts/run-cypress.sh --headed          watch it run
#
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib-common.sh"

TARGET="local"
HEADED=""

while [ $# -gt 0 ]; do
    case "$1" in
        --target) TARGET="$2"; shift 2 ;;
        --headed) HEADED="--headed"; shift ;;
        -h|--help) sed -n '2,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "Unknown argument '$1'"; exit 2 ;;
    esac
done

case "$TARGET" in
    remote|local) ;;
    *) fail "Unknown target '$TARGET'. Use 'remote' or 'local'."; exit 2 ;;
esac

main() {
    require_command node "Install it with: brew install node" || exit 1
    require_command npm  "npm ships with Node." || exit 1

    step "Cypress: target=${TARGET}"

    cd "$REPO_ROOT/cypress"
    if [ ! -d node_modules ]; then
        info "Installing Cypress dependencies (first run only)"
        npm install
    fi

    if [ "$TARGET" = "local" ]; then
        require_command python3 "Python 3 serves the local harness." || exit 1
        start_harness || exit 1
        trap stop_harness EXIT
    fi

    # Stale reports would be mixed with this run's. Cypress writes one JUnit
    # file per spec and never cleans up, so old files must go first.
    rm -rf "$REPO_ROOT/reports/cypress/junit" "$REPO_ROOT/reports/cypress/screenshots"
    mkdir -p "$REPO_ROOT/reports/cypress/junit"

    set +e
    npx cypress run --browser chrome $HEADED --expose target="$TARGET"
    local status=$?
    set -e

    if [ $status -eq 0 ]; then
        ok "Cypress suite passed."
    else
        fail "Cypress suite reported failures (exit ${status})."
    fi
    return $status
}

main
