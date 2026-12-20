#!/usr/bin/env bash
set -u
Q=/mnt/c/Users/Thanh\ Thuy\ Tran/AppData/Local/Temp/opencode/f12-prep3
CERT=$Q/edge-cert.pem
docker exec iprm-f12-demo-edge-1 cat /etc/nginx/tls/cert.pem > "$CERT"
echo "cert_sha256=$(sha256sum "$CERT" | cut -d' ' -f1)"
echo '--- certificate ---'
openssl x509 -in "$CERT" -noout -subject -issuer -dates -ext subjectAltName -fingerprint -sha256 | sed 's/^/  /'
echo '--- curl: trust ONLY this cert in-process (no OS store change) ---'
curl -s --cacert "$CERT" -o /dev/null -w 'localhost=%{http_code}\n' https://localhost:19492/api/v1/health || echo 'localhost FAILED'
curl -s --cacert "$CERT" -o /dev/null -w 'ip127=%{http_code}\n' https://127.0.0.1:19492/api/v1/health || echo 'ip127 FAILED'
echo '--- curl: hostname NOT in SAN (expect certificate hostname mismatch) ---'
curl -sS --cacert "$CERT" --resolve wronghost.invalid:19492:127.0.0.1 -o /dev/null https://wronghost.invalid:19492/api/v1/health 2>&1 | sed 's/^/  /' || true
echo '--- curl: default trust (same behaviour the browser shows) ---'
curl -sS -o /dev/null https://localhost:19492/api/v1/health 2>&1 | sed 's/^/  /' || true
