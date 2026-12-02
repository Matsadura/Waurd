#!/bin/bash
set -euo pipefail

if [[ ${1:-} == certs ]]; then
    chown 1000:0 /archive
    chmod 700 /archive
    umask 077
    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
    new_ca=false
    if [[ ! -s /ca/ca.key || ! -s /ca/ca.crt ]]; then
        new_ca=true
        bin/elasticsearch-certutil ca --silent --pem --out "$work/ca.zip"
        unzip -q "$work/ca.zip" -d "$work"
        cp "$work/ca/"* /ca/
    fi

    # Generate leaf certificates only when a service is missing one.
    for service in elasticsearch kibana; do
        dir="/certs/$service"
        if [[ "$new_ca" == true || ! -s "$dir/$service.crt" || ! -s "$dir/$service.key" ]]; then
            if [[ ! -f "$work/leaves.zip" ]]; then
                bin/elasticsearch-certutil cert --silent --pem --in /setup/instances.yml \
                    --ca-cert /ca/ca.crt --ca-key /ca/ca.key --out "$work/leaves.zip"
                unzip -q "$work/leaves.zip" -d "$work"
            fi
            cp "$work/$service/$service.key" "$dir/"
            cp "$work/$service/$service.crt" "$dir/"
        fi
        cp /ca/ca.crt "$dir/ca.crt"
        chown 1000:0 "$dir/"*.key
        chmod 600 "$dir/"*.key
        chmod 644 "$dir/"*.crt
    done
    # Logstash can read the PKCS#12 keystore directly.
    if [[ "$new_ca" == true || ! -s /certs/logstash/logstash.p12 ]]; then
        bin/elasticsearch-certutil cert --silent --name logstash \
            --dns logstash,localhost --ip 127.0.0.1 --pass "$LOGSTASH_KEYSTORE_PASSWORD" \
            --ca-cert /ca/ca.crt --ca-key /ca/ca.key --out "$work/logstash.p12"
        cp "$work/logstash.p12" /certs/logstash/
    fi
    chown 1000:0 /certs/logstash/logstash.p12
    chmod 600 /certs/logstash/logstash.p12
    cp /ca/ca.crt /certs/logstash/ca.crt
    chmod 644 /certs/logstash/ca.crt
    cp /ca/ca.crt /trust/ca.crt
    chmod 644 /trust/ca.crt
    exit 0
fi

request() {
    local output
    if ! output=$(curl --silent --show-error --fail-with-body --max-time 30 --cacert /trust/ca.crt \
        -u "elastic:$ELASTIC_PASSWORD" -H 'Content-Type: application/json' -H 'kbn-xsrf: setup' "$@"); then
        printf '%s\n' "$output" >&2
        return 1
    fi
}
es() {
    local path=$1
    shift
    request "https://elasticsearch:9200/$path" "$@"
}
kb() {
    local path=$1
    shift
    request "https://kibana:5601/$path" "$@"
}
json_string() {
    local value=$1
    value=${value//\\/\\\\}
    value=${value//\"/\\\"}
    value=${value//$'\n'/\\n}
    value=${value//$'\r'/\\r}
    value=${value//$'\t'/\\t}
    printf '"%s"' "$value"
}

echo "Configuring Elasticsearch"
es _security/user/kibana_system/_password -X POST -d "{\"password\":$(json_string "$KIBANA_PASSWORD")}"
es _security/role/waurd_logstash_writer -X PUT -d '{
  "cluster":["monitor"],
  "indices":[{"names":["logs-waurd.demo-dev"],"privileges":["create_doc"]}]
}'
es _security/user/waurd_logstash -X PUT -d "{
  \"password\":$(json_string "$LOGSTASH_PASSWORD"),\"roles\":[\"waurd_logstash_writer\"]
}"

es _snapshot/waurd-log-archive -X PUT -d '{
  "type": "fs",
  "settings": {"location": "/usr/share/elasticsearch/archive"}
}'
es _slm/policy/waurd-log-archive -X PUT -d '{
  "schedule": "0 0 2 * * ?",
  "name": "<waurd-logs-{now/d}>",
  "repository": "waurd-log-archive",
  "config": {"indices": ["logs-waurd.demo-dev"], "include_global_state": false},
  "retention": {"expire_after": "30d"}
}'

# Keep rolled-over indices for at least seven days and archive before deleting.
es _ilm/policy/waurd-retention -X PUT --data-binary @- <<'JSON'
{
  "policy": {
    "phases": {
      "hot": {"actions": {"rollover": {"max_age": "1d"}}},
      "delete": {
        "min_age": "7d",
        "actions": {
          "wait_for_snapshot": {"policy": "waurd-log-archive"},
          "delete": {}
        }
      }
    }
  }
}
JSON

es _index_template/waurd-logs -X PUT --data-binary @- <<'JSON'
{
  "index_patterns": ["logs-waurd.demo-dev"],
  "priority": 501,
  "data_stream": {},
  "template": {
    "settings": {"index.number_of_replicas": 0, "index.lifecycle.name": "waurd-retention"},
    "mappings": {"dynamic": false, "properties": {
      "@timestamp": {"type": "date"},
      "log": {"properties": {"level": {"type": "keyword"}}},
      "service": {"properties": {"name": {"type": "keyword"}}},
      "message": {"type": "match_only_text"}
    }}
  }
}
JSON

if ! es _data_stream/logs-waurd.demo-dev >/dev/null 2>&1; then
    es _data_stream/logs-waurd.demo-dev -X PUT
fi

# Wait for Kibana, then create a simple data view.
echo "Waiting for Kibana"
for attempt in {1..60}; do
    if kb api/data_views >/dev/null 2>&1; then
        break
    fi
    if [[ $attempt == 60 ]]; then
        echo "Kibana did not become ready" >&2
        exit 1
    fi
    sleep 5
done

if ! kb api/data_views/data_view/waurd-logs >/dev/null 2>&1; then
    kb api/data_views/data_view -X POST --data-binary @- <<'JSON'
{
  "data_view": {
    "id": "waurd-logs",
    "name": "Waurd Logs",
    "title": "logs-waurd.demo-dev",
    "timeFieldName": "@timestamp"
  }
}
JSON
fi
kb api/data_views/default -X POST -d '{"data_view_id":"waurd-logs","force":false}'

if ! kb api/dashboards/waurd-log-overview >/dev/null 2>&1; then
    kb api/dashboards/waurd-log-overview -X PUT --data-binary @/setup/log-dashboard.json
fi

echo "ELK setup complete"
