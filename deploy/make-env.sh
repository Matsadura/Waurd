#!/bin/sh
# Writes /opt/waurd/.env once, with passwords generated on the server.
set -e
cd /opt/waurd
[ -f .env ] && { echo ".env exists, kept"; exit 0; }
DOMAIN=waurd.duckdns.org
umask 077
cat > .env <<EOT
DOMAIN=$DOMAIN
ENVIRONMENT=production
PROJECT_NAME=Waurd
DB_NAME=waurd
DB_USER=waurd
DB_PASSWORD=$(openssl rand -hex 24)
DB_ROOT_PASSWORD=$(openssl rand -hex 24)
COOKIE_SECURE=true
CORS_ORIGINS=["https://$DOMAIN"]
PASSWORD_RESET_URL=https://$DOMAIN/reset-password
GOOGLE_REDIRECT_URI=https://$DOMAIN/api/v1/auth/google/callback
GOOGLE_FRONTEND_REDIRECT_URI=https://$DOMAIN
EOT
echo ".env written"
