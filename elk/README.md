# Waurd - ELK Logging Stack

## Overview

Waurd uses the ELK Stack (Elasticsearch, Logstash and Kibana) to collect, process, store and visualize application logs.

The stack automatically collects logs from the frontend and backend using a dedicated log-forwarder service.

## Architecture

```text
Frontend / Backend
        |
        v
  Log-forwarder
        |
        v
     Logstash
        |
        v
   Elasticsearch
        |
        v
      Kibana
```

## Services

### 1. Log-forwarder

Automatically collects Docker logs from the frontend and backend.

- Uses `forward-logs.sh` to collect container logs.
- Uses the Docker socket to communicate with the host Docker daemon.
- Starts with the last 50 log lines from each selected service.
- Continues following new logs automatically.
- Sends logs to Logstash using HTTP authentication.

### 2. Logstash

Receives, processes and forwards logs to Elasticsearch.

- HTTP input listens on port `8443`.
- Authenticates incoming requests using the `waurd` user.
- Drops `/health` requests to avoid storing healthcheck events.
- Extracts container names and timestamps from incoming messages.
- Normalizes service names using the `waurd-` prefix.
- Sends processed logs to Elasticsearch.

### 3. Elasticsearch

Stores and indexes the collected logs.

- Uses authentication and role-based permissions.
- Stores logs in the `logs-waurd.game-devops` data stream.
- Uses an index template to define field mappings.
- Uses Index Lifecycle Management (ILM) to manage log retention.
- Stores snapshot backups separately from the main index data.

### 4. Kibana

Provides the interface for searching and visualizing logs.

Our Kibana configuration includes:

- A `Waurd Logs` data view.
- `@timestamp` as the time field.
- A `Waurd Log Overview` dashboard.
- A log count metric.
- A line chart showing log volume over time.

The dashboard initially displays the last seven days.

### 5. Setup

A one-time configuration container that prepares Elasticsearch and Kibana.

It configures:

- Elasticsearch users and roles.
- Logstash authentication.
- Snapshot repository and lifecycle policy.
- Index lifecycle policy.
- Index template and data stream.
- Kibana data view and dashboard.

It exits after completing the configuration.

### 6. Archive-init

Prepares the snapshot archive directory before Elasticsearch starts.

It sets the correct ownership and permissions so Elasticsearch can write snapshot backups.

## Storage

The stack uses three persistent Docker volumes:

| Volume | Purpose |
|---|---|
| `elk_index_data` | Elasticsearch indices and log data |
| `elk_archive` | Elasticsearch snapshot backups |
| `kibana_state` | Persistent Kibana data |

## Log Retention and Backups

**Index Lifecycle Management (ILM)**

- Rolls over indices after one day.
- Keeps indices for at least seven days.
- Waits for a successful snapshot before deleting an index.

**Snapshot Lifecycle Management (SLM)**

- Creates snapshots daily at 02:00.
- Keeps snapshots for 30 days.

## Authentication

| Connection | Username | Password |
|---|---|---|
| Setup → Elasticsearch | `elastic` | `ELASTIC_PASSWORD` |
| Kibana → Elasticsearch | `kibana_system` | `KIBANA_PASSWORD` |
| Logstash → Elasticsearch | `waurd_logstash` | `LOGSTASH_PASSWORD` |
| Log-forwarder → Logstash | `waurd` | `LOG_INGEST_PASSWORD` |

## Running the Stack

Start the services:

```bash
docker compose up -d
```

Check service status:

```bash
docker compose ps
```

Open Kibana:

```text
http://localhost:5601
```

Use the `elastic` account and `ELASTIC_PASSWORD` to log in.
