#!/bin/bash
set -euo pipefail

# Send authenticated HTTP requests and display the response body if a request fails
request() {
    local output

    if ! output=$(curl --silent --show-error --fail-with-body --max-time 30 \
        -u "elastic:$ELASTIC_PASSWORD" -H 'Content-Type: application/json' -H 'kbn-xsrf: setup' "$@"); then
        printf '%s\n' "$output" >&2
        return 1
    fi
}

# Send requests to Elasticsearch.
es() {
    local path=$1
    shift
    request "http://elasticsearch:9200/$path" "$@"
}

# Send requests to Kibana.
kb() {
    local path=$1
    shift
    request "http://kibana:5601/$path" "$@"
}

# Update Kibana's password
es _security/user/kibana_system/_password -X POST \
    -d "{\"password\":\"$KIBANA_PASSWORD\"}"

# Create Logstash's role and user
es _security/role/waurd_logstash_writer -X PUT \
    --data-binary @/setup/config/logstash-role.json

es _security/user/waurd_logstash -X PUT \
    -d "{\"password\":\"$LOGSTASH_PASSWORD\",\"roles\":[\"waurd_logstash_writer\"]}"

# Configure the snapshot repository and snapshot lifecycle policy
es _snapshot/waurd-log-archive -X PUT \
    --data-binary @/setup/config/snapshot-repository.json

es _slm/policy/waurd-log-archive -X PUT \
    --data-binary @/setup/config/slm-policy.json

# Configure the index lifecycle policy and index template
es _ilm/policy/waurd-retention -X PUT \
    --data-binary @/setup/config/ilm-policy.json

es _index_template/waurd-logs -X PUT \
    --data-binary @/setup/config/index-template.json

# Create the data stream if it does not already exist
if ! es _data_stream/logs-waurd.game-devops >/dev/null 2>&1; then
    es _data_stream/logs-waurd.game-devops -X PUT
fi

# Wait for Kibana to become available
for attempt in {1..60}; do
    if kb api/data_views >/dev/null 2>&1; then
        break
    fi
 
    if [[ $attempt == 60 ]]; then #if reach 60 and kibana still unavailable
        echo "Kibana did not become ready" >&2
        exit 1
    fi

    sleep 5
done

# Create the data view if it does not already exist
if ! kb api/data_views/data_view/waurd-logs >/dev/null 2>&1; then
    kb api/data_views/data_view -X POST \
        --data-binary @/setup/config/data-view.json
fi

# Set Waurd Logs as the default data view
kb api/data_views/default -X POST \
    -d '{"data_view_id":"waurd-logs","force":false}'

# Import the dashboard if it does not already exist
if ! kb api/dashboards/waurd-log-overview >/dev/null 2>&1; then
    kb api/dashboards/waurd-log-overview -X PUT \
        --data-binary @/setup/log-dashboard.json
fi

echo "ELK setup complete"
