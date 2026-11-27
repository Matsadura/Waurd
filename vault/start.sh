#!/bin/bash
set -e

# Always move to the project root
cd "$(dirname "$0")/.."

echo "================================"
echo "       WAURD VAULT SETUP"
echo "================================"

# 1. Generate TLS certificates
echo ""
echo "[1/6] Checking TLS certificates..."
bash vault/generate-certs.sh

# 2. Fix permissions before starting Vault
echo ""
echo "[2/6] Preparing Vault permissions..."


# need to change because this run everytime 
docker compose run --rm --user root --entrypoint sh vault -c '
    chown -R 100:1000 /vault/data
    chown 100:1000 /vault/certs/vault.key
    chmod 640 /vault/certs/vault.key
'

# 3. Start Vault
echo ""
echo "[3/6] Starting Vault..."
docker compose up -d vault

# 4. Wait for Vault
echo ""
echo "[4/6] Waiting for Vault..."

STATUS=""

for i in {1..30}; do
    STATUS=$(docker compose exec -T vault vault status 2>&1 || true)

    if echo "$STATUS" | grep -q "Initialized"; then
        break
    fi

    sleep 2
done

if ! echo "$STATUS" | grep -q "Initialized"; then
    echo "ERROR: Vault did not become ready."
    docker compose logs --tail=30 vault
    exit 1
fi

# Initialize only on the first run
if echo "$STATUS" | grep -q "Initialized.*false"; then
    echo "Vault is not initialized. Initializing..."
    docker compose exec vault vault operator init

    echo ""
    echo "IMPORTANT: Save your unseal keys and root token securely."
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

# 5. Authenticate
echo ""
echo "[5/6] Checking Vault authentication..."

if ! docker compose exec -T vault vault token lookup >/dev/null 2>&1; then
    echo "Please enter your Vault root token:"
    docker compose exec vault vault login
fi

docker compose exec -T vault vault token lookup >/dev/null

# Configure Vault and AppRole
echo "Configuring Vault..."
bash vault/configure.sh

echo "Generating AppRole credentials..."
bash vault/setup-approle.sh

# 6. Load secrets
echo ""
echo "[6/6] Loading Waurd secrets..."
bash vault/load-secrets.sh

echo ""
echo "================================"
echo "   VAULT SETUP COMPLETED!"
echo "================================"
echo "Vault UI: https://127.0.0.1:18201"
