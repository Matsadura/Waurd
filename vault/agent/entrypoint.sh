#!/bin/sh
set -eu

echo "Preparing AppRole credentials..."

: "${VAULT_ROLE_ID:?VAULT_ROLE_ID is required}"
: "${VAULT_SECRET_ID:?VAULT_SECRET_ID is required}"

mkdir -p /tmp/vault-credentials
mkdir -p /vault/secrets

umask 077

printf '%s' "$VAULT_ROLE_ID" \
    > /tmp/vault-credentials/role_id

printf '%s' "$VAULT_SECRET_ID" \
    > /tmp/vault-credentials/secret_id

unset VAULT_ROLE_ID VAULT_SECRET_ID

echo "Starting Vault Agent..."

exec vault agent -config=/vault/agent/agent.hcl
