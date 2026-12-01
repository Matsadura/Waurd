#!/bin/sh
set -eu
umask 077

work_dir=$(mktemp -d)
trap 'rm -rf "$work_dir"' EXIT

certutil=/usr/share/elasticsearch/bin/elasticsearch-certutil

if [ ! -s /ca/ca.crt ] || [ ! -s /ca/ca.key ]; then
  "$certutil" ca --silent --pem --days 1825 --out "$work_dir/ca.zip"
  unzip -q "$work_dir/ca.zip" -d "$work_dir"
  install -m 600 "$work_dir/ca/ca.key" /ca/ca.key
  install -m 644 "$work_dir/ca/ca.crt" /ca/ca.crt
fi

if [ ! -s /tls/kibana.crt ] || [ ! -s /tls/kibana.key ] ||
   ! cmp -s /ca/ca.crt /tls/ca.crt; then
  "$certutil" cert --silent --pem --name kibana \
    --dns localhost --ip 127.0.0.1 \
    --ca-cert /ca/ca.crt --ca-key /ca/ca.key \
    --out "$work_dir/kibana.zip"
  unzip -q "$work_dir/kibana.zip" -d "$work_dir"
  install -m 600 -o 1000 "$work_dir/kibana/kibana.key" /tls/kibana.key
  install -m 644 "$work_dir/kibana/kibana.crt" /tls/kibana.crt
  install -m 644 /ca/ca.crt /tls/ca.crt
fi
