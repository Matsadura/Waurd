#!/bin/bash
set -e

cd "$(dirname "$0")/.."

# Local file containing Waurd secrets
SECRETS_FILE="vault/secrets.env"

# Make sure the secrets file exists
if [ ! -f "$SECRETS_FILE" ]; then
    echo "ERROR: $SECRETS_FILE not found."
    exit 1
fi

echo "Checking Vault..."

STATUS=$(docker compose exec -T vault vault status 2>&1 || true)

if echo "$STATUS" | grep -q "Sealed.*true"; then
    echo "ERROR: Vault is sealed. Please unseal it first."
    exit 1
fi

if ! echo "$STATUS" | grep -q "Initialized.*true"; then
    echo "ERROR: Vault is not initialized."
    exit 1
fi

# Load secrets from the local environment file
echo "Loading secrets from $SECRETS_FILE..."

set -a #Automatically export new variables.
source "$SECRETS_FILE" # Load variables from the secrets file.
set +a #Stop automatically exporting future variables

# Make sure all required secrets are defined and non-empty
: "${DB_PASSWORD:?DB_PASSWORD is missing}"
: "${DB_ROOT_PASSWORD:?DB_ROOT_PASSWORD is missing}"
: "${DB_USER_PASSWORD:?DB_USER_PASSWORD is missing}"
: "${GOOGLE_CLIENT_SECRET:?GOOGLE_CLIENT_SECRET is missing}"

# Upload secrets to Vault using the KV v2 engine
echo "Uploading secrets to Vault..."

docker compose exec -T \
    -e DB_PASSWORD="$DB_PASSWORD" \
    -e DB_ROOT_PASSWORD="$DB_ROOT_PASSWORD" \
    -e DB_USER_PASSWORD="$DB_USER_PASSWORD" \
    -e GOOGLE_CLIENT_SECRET="$GOOGLE_CLIENT_SECRET" \
    vault sh -c '
        vault kv put kv/waurd/backend \
            DB_PASSWORD="$DB_PASSWORD" \
            DB_ROOT_PASSWORD="$DB_ROOT_PASSWORD" \
            DB_USER_PASSWORD="$DB_USER_PASSWORD" \
            GOOGLE_CLIENT_SECRET="$GOOGLE_CLIENT_SECRET"
    '
echo "Secrets uploaded successfully to kv/waurd."
