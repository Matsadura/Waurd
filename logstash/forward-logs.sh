#!/usr/bin/env bash
set -euo pipefail

docker compose logs --no-color --timestamps "$@" |
    docker compose exec -T logstash bash -e -c '
        while IFS= read -r line; do
            # Keep ingestion diagnostics in Docker to avoid feeding them back into Logstash.
            case "$line" in
                logstash-*[\|]*"[logstash.codecs."*|\
                logstash-*[\|]*"[logstash.inputs."*|\
                logstash-*[\|]*"[logstash.outputs."*) continue ;;
            esac
            printf "%s" "$line" |
                curl -fsS --retry 3 --max-time 15 --cacert config/certs/ca.crt \
                    -u "generator:$LOG_INGEST_PASSWORD" --data-binary @- \
                    https://localhost:8443/ >/dev/null
        done
    '
