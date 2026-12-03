#!/bin/bash
set -e

# move to the project root
cd "$(dirname "$0")/.."

# Generate TLS certificates
bash vault/generate-certs.sh

# fix permissions
if [ ! -f vault/.permissions-fixed ]; then
    docker compose run --rm --user root --entrypoint sh vault -c '
        chown -R 100:1000 /vault/data
        chown 100:1000 /vault/certs/vault.key
        chmod 640 /vault/certs/vault.key
    '

    touch vault/.permissions-fixed
fi

# Start Vault
docker compose up -d vault

# Wait for Vault
STATUS=""

for i in {1..30}; do
    STATUS=$(docker compose exec -T vault vault status 2>&1 || true)

    if echo "$STATUS" | grep -q "Initialized"; then
        break
    fi

    sleep 2
done

# Initialize only on the first run
if echo "$STATUS" | grep -q "Initialized.*false"; then
    echo "Vault is not initialized. Initializing..."
    docker compose exec vault vault operator init

    echo "Unseal Vault, then run ./vault/start.sh again."
    exit 0
fi

# Check if Vault is sealed
if echo "$STATUS" | grep -q "Sealed.*true"; then
    echo ""
    echo "Vault is sealed."
    echo "Run the following command three times with different keys:"
    echo "docker compose exec vault vault operator unseal"
    echo ""
    echo "After unsealing, run ./vault/start.sh again."
    exit 0
fi

# Authenticate - Token
if ! docker compose exec -T vault vault token lookup >/dev/null 2>&1; then
    echo "Please enter your Vault root token:"
    docker compose exec vault vault login
fi

# Verify Vault authentication; stop if the token is invalid.
docker compose exec -T vault vault token lookup >/dev/null || exit 1    

# Configure Vault and Generating AppRole credentials
bash vault/setup-approle.sh

# Load secrets
bash vault/load-secrets.sh

echo "================================"
echo "   VAULT SETUP COMPLETED!"
echo "================================"
echo "Vault UI: https://127.0.0.1:18201"
