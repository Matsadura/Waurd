
#!/bin/sh
set -eu

SECRET_FILE="/run/waurd-secrets/database.env"

echo "Waiting for Vault secrets..."

until [ -s "$SECRET_FILE" ]; do
    sleep 1
done

while IFS='=' read -r name value; do
    case "$name" in
        DB_USER_PASSWORD_B64)
            DB_PASSWORD="$(printf '%s' "$value" | base64 -d)"
            export DB_PASSWORD
            ;;
        GOOGLE_CLIENT_SECRET_B64)
            GOOGLE_CLIENT_SECRET="$(printf '%s' "$value" | base64 -d)"
            export GOOGLE_CLIENT_SECRET
            ;;
    esac
done < "$SECRET_FILE"

: "${DB_PASSWORD:?Missing database password}"

echo "Running database migrations..."

exec sh -c 'alembic upgrade head && exec fastapi dev src/backend/main.py --port 8000 --host 0.0.0.0'

