#!/bin/sh
# One image, two process types (Railway: set OJA_PROCESS=worker on the worker service).
#   web    (default): migrate, then serve the API on $PORT
#   worker          : arq timers + the nightly retention purge
set -e
case "${OJA_PROCESS:-web}" in
  worker)
    exec arq oja.worker.WorkerSettings
    ;;
  web)
    alembic upgrade head
    exec uvicorn oja.main:app --host "${HOST:-0.0.0.0}" --port "${PORT:-8080}" --proxy-headers --forwarded-allow-ips='*'
    ;;
  *)
    echo "unknown OJA_PROCESS=${OJA_PROCESS}" >&2
    exit 64
    ;;
esac
