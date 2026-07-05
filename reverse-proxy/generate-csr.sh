#!/usr/bin/env bash
# Generates a private key + CSR for the internal CA to sign.
# 1. Copy san.cnf.example to san.cnf and fill in your real CN/SAN entries.
# 2. Run this script.
# 3. Submit certs/dab.csr to your internal CA.
# 4. Save what the CA returns as certs/dab.crt (+ any intermediate chain),
#    then build certs/fullchain.crt (see README.md).
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p certs

if [ ! -f san.cnf ]; then
  echo "san.cnf not found. Copy san.cnf.example to san.cnf and edit CN/SAN first." >&2
  exit 1
fi

openssl req -new -newkey rsa:2048 -nodes \
  -keyout certs/dab.key \
  -out certs/dab.csr \
  -config san.cnf

chmod 600 certs/dab.key
echo "Created certs/dab.key (private key) and certs/dab.csr (submit this to your CA)."
