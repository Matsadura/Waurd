#!/bin/bash
set -euo pipefail

# Generate the Certificate Authority (CA) if it does not already exist.
# Prepare the archive directory permissions and protect generated private files.
# Use a temporary workspace to generate and extract the CA files,
# then copy the CA certificate and private key into the persistent /ca directory.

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

    # Generate certificates only when a service is missing one.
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

    # Generate Logstash's TLS certificate and distribute the CA certificate to trusted services.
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

# Send authenticated HTTPS requests and display the response body if a request fails
request() {
    local output

    if ! output=$(curl --silent --show-error --fail-with-body --max-time 30 --cacert /trust/ca.crt \
        -u "elastic:$ELASTIC_PASSWORD" -H 'Content-Type: application/json' -H 'kbn-xsrf: setup' "$@"); then
        printf '%s\n' "$output" >&2
        return 1
    fi
}

# Send requests to Elasticsearch.
es() {
    local path=$1
    shift
    request "https://elasticsearch:9200/$path" "$@"
}

# Send requests to Kibana.
kb() {
    local path=$1
    shift
    request "https://kibana:5601/$path" "$@"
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
