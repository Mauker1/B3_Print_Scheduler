#!/bin/sh
# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
# Print Scheduler, installed without Bespok3d. The standalone installer writes this file into
# /etc/init.d and its uninstaller removes it. The U1's rcS runs every S?? script there at boot with
# "start". No restart when the service dies, the same as under Bespok3d.
PID_FILE="@@PID_FILE@@"
LOG_FILE="@@LOG_FILE@@"
export LOG_FILE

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

stop_service() {
    start-stop-daemon -K -q -p "$PID_FILE" 2>/dev/null
    rm -f "$PID_FILE"
}

case "$1" in
    start) start_service ;;
    stop) stop_service ;;
    restart)
        stop_service
        sleep 1
        start_service
        ;;
    *)
        echo "Usage: $0 {start|stop|restart}" >&2
        exit 1
        ;;
esac
