#!/bin/bash
set -e

cd "$(dirname "$0")/.."

echo "Checking Vault status..."

# Check whether Vault is initialized and unsealed
STATUS=$(docker compose exec -T vault vault status 2>&1 || true)

if echo "$STATUS" | grep -q "Sealed.*true"; then
    echo "ERROR: Vault is sealed. Please unseal it first."
    exit 1
fi

if ! echo "$STATUS" | grep -q "Initialized.*true"; then
    echo "ERROR: Vault is not initialized. Run ./vault/start.sh first."
    exit 1
fi

echo "Vault is ready."

# Enable KV v2 only if it is not already enabled
echo "Checking KV v2..."

if ! docker compose exec -T vault vault secrets list | grep -q '^kv/'; then
    echo "Enabling KV v2..."
    docker compose exec -T vault vault secrets enable -path=kv kv-v2
else
    echo "KV v2 is already enabled."
fi

# Install or update the Waurd policy
echo "Installing Waurd policy..."

docker compose exec -T vault vault policy write waurd-policy - \
    < vault/policies/waurd-policy.hcl

# Enable AppRole authentication only if it is not already enabled
echo "Checking AppRole..."

if ! docker compose exec -T vault vault auth list | grep -q '^approle/'; then
    echo "Enabling AppRole..."
    docker compose exec -T vault vault auth enable approle
else
    echo "AppRole is already enabled."
fi

# Create or update the backend AppRole
echo "Configuring Waurd backend role..."

docker compose exec -T vault vault write auth/approle/role/waurd-backend \
    token_policies="waurd-policy" \
    token_ttl="1h" \
    token_max_ttl="4h"

echo "Generating AppRole credentials..."

ROLE_ID=$(docker compose exec -T vault \
    vault read -field=role_id auth/approle/role/waurd-backend/role-id)

SECRET_ID=$(docker compose exec -T vault \
    vault write -f -field=secret_id auth/approle/role/waurd-backend/secret-id)

umask 077

printf 'VAULT_ROLE_ID=%s\nVAULT_SECRET_ID=%s\n' \
    "$ROLE_ID" "$SECRET_ID" > vault/approle.env

unset ROLE_ID SECRET_ID

chmod 600 vault/approle.env

echo "AppRole credentials generated successfully."
echo "Vault configuration completed successfully!"
