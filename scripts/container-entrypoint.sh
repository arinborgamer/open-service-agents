#!/usr/bin/env bash
set -eu

if [[ "$(id -u)" == "0" ]]; then
    chown osa:osa /data
    exec gosu osa bash "$0" "$@"
fi

if [[ "${OSA_RUN_WORKERS:-false}" != "true" || "${1:-}" != "serve" ]]; then
    exec osa "$@"
fi

pids=()
stop_children() {
    kill "${pids[@]}" 2>/dev/null || true
    wait || true
}
trap 'stop_children; exit 0' TERM INT

for worker in worker reader-worker mail-worker; do
    osa "$worker" &
    pids+=("$!")
done
osa "$@" &
pids+=("$!")

set +e
wait -n
status=$?
stop_children
exit "$status"
