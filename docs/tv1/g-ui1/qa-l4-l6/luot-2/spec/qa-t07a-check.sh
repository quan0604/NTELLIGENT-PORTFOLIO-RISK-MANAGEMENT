#!/bin/sh
# QA lượt 2 · kiểm T07(a) ở mức API trên stack HTTPS của ứng viên.
# Dùng: sh qa-t07a-check.sh <base_url> <admin_email> <admin_password>
# In bằng chứng và thoát 0 khi: lần đầu 201 không có Idempotent-Replayed; gửi lại cùng khóa/payload
# trả 201 + Idempotent-Replayed: true + cùng id; holdings cash=1000.00; lịch sử total=1.
set -eu

base="$1"; email="$2"; password="$3"
jar="$(mktemp)"; h1="$(mktemp)"; h2="$(mktemp)"
trap 'rm -f "$jar" "$h1" "$h2"' EXIT

login_code=$(curl -sk -c "$jar" -o /dev/null -w '%{http_code}' \
  -H "Origin: $base" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$email\",\"password\":\"$password\"}" "$base/api/v1/auth/login")
[ "$login_code" = "200" ] || { echo "FAIL đăng nhập: $login_code"; exit 1; }
csrf=$(curl -sk -b "$jar" "$base/api/v1/auth/me" | python -c 'import json,sys;print(json.load(sys.stdin)["csrf_token"])')
pid=$(curl -sk -b "$jar" -H "X-CSRF-Token: $csrf" -H "Origin: $base" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: qa-l2-$(date +%s)-p" -d '{"name":"QA L2 T07a","base_currency":"USD"}' \
  "$base/api/v1/portfolios" | python -c 'import json,sys;print(json.load(sys.stdin)["id"])')
key="qa-l2-replay-$(date +%s)"

first=$(curl -sk -b "$jar" -D "$h1" -H "X-CSRF-Token: $csrf" -H "Origin: $base" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: $key" -d '{"type":"deposit","trade_date":"2026-10-13","amount":"1000.00"}' \
  "$base/api/v1/portfolios/$pid/transactions")
first_id=$(printf '%s' "$first" | python -c 'import json,sys;print(json.load(sys.stdin)["id"])')
if grep -qi '^idempotent-replayed:' "$h1"; then echo "FAIL lần đầu đã có Idempotent-Replayed"; exit 1; fi

replay=$(curl -sk -b "$jar" -D "$h2" -H "X-CSRF-Token: $csrf" -H "Origin: $base" -H 'Content-Type: application/json' \
  -H "Idempotency-Key: $key" -d '{"type":"deposit","trade_date":"2026-10-13","amount":"1000.00"}' \
  "$base/api/v1/portfolios/$pid/transactions")
replay_id=$(printf '%s' "$replay" | python -c 'import json,sys;print(json.load(sys.stdin)["id"])')
replayed=$(grep -i '^idempotent-replayed:' "$h2" | tr -d '\r' | awk '{print $2}')
cash=$(curl -sk -b "$jar" "$base/api/v1/portfolios/$pid/holdings" | python -c 'import json,sys;print(json.load(sys.stdin)["cash"])')
total=$(curl -sk -b "$jar" "$base/api/v1/portfolios/$pid/transactions" | python -c 'import json,sys;print(json.load(sys.stdin)["total"])')

echo "first_id=$first_id"
echo "replay_id=$replay_id"
echo "idempotent_replayed=${replayed:-<không có>}"
echo "cash=$cash"
echo "history_total=$total"

[ "$first_id" = "$replay_id" ] || { echo "FAIL id khác nhau"; exit 1; }
[ "$replayed" = "true" ] || { echo "FAIL thiếu Idempotent-Replayed: true"; exit 1; }
[ "$cash" = "1000.00" ] || { echo "FAIL số dư đổi quá một lần"; exit 1; }
[ "$total" = "1" ] || { echo "FAIL sổ không đúng một dòng"; exit 1; }
echo "PASS T07(a) · cùng id, replay=1, cash=1000.00, total=1"
