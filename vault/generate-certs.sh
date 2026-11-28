#!/bin/bash
set -e

cd "$(dirname "$0")/.."

CERT_DIR="vault/certs"
mkdir -p "$CERT_DIR"

if [ -f "$CERT_DIR/ca.crt" ] && \
   [ -f "$CERT_DIR/vault.crt" ] && \
   [ -f "$CERT_DIR/vault.key" ]; then
    echo "TLS certificates already exist."
    exit 0
fi

umask 077

echo "Generating internal CA..."

openssl genrsa -out "$CERT_DIR/ca.key" 4096

openssl req -x509 -new -key "$CERT_DIR/ca.key" \
    -sha256 -days 3650 \
    -subj "/CN=Waurd-Vault-CA" \
    -addext "basicConstraints=critical,CA:TRUE" \
    -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -out "$CERT_DIR/ca.crt"

echo "Generating Vault server certificate..."

openssl req -new -newkey rsa:2048 -nodes \
    -keyout "$CERT_DIR/vault.key" \
    -subj "/CN=vault" \
    -out "$CERT_DIR/vault.csr"

cat > "$CERT_DIR/ext.cnf" <<EOF
basicConstraints=CA:FALSE
keyUsage=digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:vault,DNS:localhost,IP:127.0.0.1
EOF

openssl x509 -req \
    -in "$CERT_DIR/vault.csr" \
    -CA "$CERT_DIR/ca.crt" \
    -CAkey "$CERT_DIR/ca.key" \
    -CAcreateserial \
    -out "$CERT_DIR/vault.crt" \
    -days 825 -sha256 \
    -extfile "$CERT_DIR/ext.cnf"

rm -f "$CERT_DIR/vault.csr" "$CERT_DIR/ext.cnf" "$CERT_DIR/ca.srl"

chmod 600 "$CERT_DIR/ca.key" "$CERT_DIR/vault.key"
chmod 644 "$CERT_DIR/ca.crt" "$CERT_DIR/vault.crt"

echo "Vault TLS certificates generated successfully!"
