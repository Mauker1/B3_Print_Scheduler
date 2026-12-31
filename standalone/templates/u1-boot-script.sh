#!/bin/sh
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# Print Scheduler, installed without Bespok3d. The standalone installer writes this file into
# /etc/init.d and its uninstaller removes it. The U1's rcS runs every S?? script there at boot with
# "start". No restart when the service dies, the same as under Bespok3d.
PID_FILE="@@PID_FILE@@"
LOG_FILE="@@LOG_FILE@@"
export LOG_FILE
STOP_WITHIN_SECONDS=20

service_is_running() {
    [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null
}

# The service's words come after the -c script as its $0 and $@, each one already quoted for the
# shell by the installer, so no word is ever parsed twice. sh then becomes the service, with its
# output added to the log, and the pid in the pid file is the service's own.
start_service() {
    service_is_running && return 0
    # shellcheck disable=SC2016  # $0, $@ and $LOG_FILE are for the inner sh, not for this one
    start-stop-daemon -S -b -m -p "$PID_FILE" -x /bin/sh -- \
        -c 'exec "$0" "$@" >>"$LOG_FILE" 2>&1' @@SERVICE_WORDS@@
}

# A process that has ended and was not collected yet still answers to its number, so its state is
# read as well.
process_has_ended() {
    kill -0 "$1" 2>/dev/null || return 0
    grep -q '^State:[[:space:]]*Z' "/proc/$1/status" 2>/dev/null
}

# Returns only once the service has ended. A new one started before that finds the port taken.
stop_service() {
    [ -f "$PID_FILE" ] || return 0
    service_pid="$(cat "$PID_FILE")"
    start-stop-daemon -K -q -p "$PID_FILE" 2>/dev/null
    seconds_waited=0
    until process_has_ended "$service_pid"; do
        if [ "$seconds_waited" -ge "$STOP_WITHIN_SECONDS" ]; then
            echo "The service (process $service_pid) has not ended" >&2
            return 1
        fi
        sleep 1
        seconds_waited=$((seconds_waited + 1))
    done
    rm -f "$PID_FILE"
}

case "$1" in
    start) start_service ;;
    stop) stop_service ;;
    restart)
        stop_service && start_service
        ;;
    *)
        echo "Usage: $0 {start|stop|restart}" >&2
        exit 1
        ;;
esac
