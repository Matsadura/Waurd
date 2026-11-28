
#!/bin/sh
set -eu

SECRET_FILE="/run/waurd-secrets/database.env"

echo "Waiting for Vault secrets..."

until [ -s "$SECRET_FILE" ]; do
    sleep 1
done

while IFS='=' read -r name value; do
    case "$name" in
        DB_ROOT_PASSWORD_B64)
            MYSQL_ROOT_PASSWORD="$(printf '%s' "$value" | base64 -d)"
            export MYSQL_ROOT_PASSWORD
            ;;
        DB_USER_PASSWORD_B64)
            MYSQL_PASSWORD="$(printf '%s' "$value" | base64 -d)"
            export MYSQL_PASSWORD
            ;;
    esac
done < "$SECRET_FILE"

: "${MYSQL_ROOT_PASSWORD:?Missing MySQL root password}"
: "${MYSQL_PASSWORD:?Missing MySQL application password}"

echo "Starting MySQL..."

exec /usr/local/bin/docker-entrypoint.sh mysqld

