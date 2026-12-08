#!/usr/bin/env bash
# Shared helpers for the run-*.sh scripts.
#
# Sourced, never executed directly.

# Repository root, derived from this file's location so the scripts work from
# any working directory -- including Jenkins, which does not run them from here.
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export REPO_ROOT

# --------------------------------------------------------------------- output

colour() { if [ -t 1 ]; then printf '\033[%sm%s\033[0m\n' "$1" "$2"; else printf '%s\n' "$2"; fi; }
info()   { colour '0;36' "[info]  $*"; }
ok()     { colour '0;32' "[ok]    $*"; }
warn()   { colour '0;33' "[warn]  $*"; }
fail()   { colour '0;31' "[fail]  $*"; }
step()   { printf '\n'; colour '1;37' "==> $*"; }

# ------------------------------------------------------------------ java setup

# Java 21 is the project's target. The machine also has JDK 17 on the PATH and
# JDK 27 under Homebrew, and Maven otherwise picks whichever it finds first, so
# JAVA_HOME is set explicitly for the process rather than left to chance.
#
# This exports JAVA_HOME for this script's children only. It does not touch
# ~/.zshrc or any other shell configuration.
setup_java() {
    local candidate
    for candidate in \
        "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home" \
        "$(/usr/libexec/java_home -v 21 2>/dev/null)" \
        "${JAVA_HOME:-}"
    do
        if [ -n "$candidate" ] && [ -x "$candidate/bin/java" ]; then
            export JAVA_HOME="$candidate"
            export PATH="$JAVA_HOME/bin:$PATH"
            info "JAVA_HOME = $JAVA_HOME"
            java -version 2>&1 | head -1 | sed 's/^/        /'
            return 0
        fi
    done
    fail "No Java 21 found. Install it with: brew install openjdk@21"
    return 1
}

require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        fail "'$1' is not on the PATH. $2"
        return 1
    fi
    return 0
}

# --------------------------------------------------------- local harness server

HARNESS_PORT="${HARNESS_PORT:-8000}"
HARNESS_PIDFILE="$REPO_ROOT/local-app/.harness.pid"

harness_is_up() {
    curl -fsS --max-time 2 "http://127.0.0.1:${HARNESS_PORT}/api/health" >/dev/null 2>&1
}

# Starts the harness only if it is not already serving, and remembers whether
# this script started it so stop_harness does not kill someone else's server.
start_harness() {
    if harness_is_up; then
        info "Local harness already serving on port ${HARNESS_PORT}"
        HARNESS_STARTED_BY_US=0
        return 0
    fi

    info "Starting the local harness on port ${HARNESS_PORT}"
    python3 "$REPO_ROOT/local-app/server.py" --port "$HARNESS_PORT" \
        > "$REPO_ROOT/local-app/harness.log" 2>&1 &
    echo $! > "$HARNESS_PIDFILE"
    HARNESS_STARTED_BY_US=1

    local attempt
    for attempt in $(seq 1 40); do
        if harness_is_up; then
            ok "Harness is up (pid $(cat "$HARNESS_PIDFILE"))"
            return 0
        fi
        sleep 0.25
    done

    fail "The harness did not come up within 10s. See local-app/harness.log"
    return 1
}

stop_harness() {
    if [ "${HARNESS_STARTED_BY_US:-0}" != "1" ]; then
        return 0
    fi
    if [ -f "$HARNESS_PIDFILE" ]; then
        local pid
        pid="$(cat "$HARNESS_PIDFILE")"
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
            info "Stopped the harness (pid $pid)"
        fi
        rm -f "$HARNESS_PIDFILE"
    fi
}
