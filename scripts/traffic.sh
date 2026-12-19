#!/usr/bin/env bash
# Generates demo traffic so metrics, logs and traces have data.
set -u
URL=${1:-http://localhost:8080}
for i in $(seq 1 40); do
  id=$(curl -s -X POST "$URL/tasks" -H 'Content-Type: application/json' -d "{\"title\":\"task $i\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["id"])')
  curl -s "$URL/tasks" >/dev/null
  curl -s -X PUT "$URL/tasks/$id" -H 'Content-Type: application/json' -d '{"done":true}' >/dev/null
  [ $((i % 4)) -eq 0 ] && curl -s -X DELETE "$URL/tasks/$id" >/dev/null
  [ $((i % 5)) -eq 0 ] && curl -s "$URL/tasks/does-not-exist" >/dev/null
  [ $((i % 7)) -eq 0 ] && curl -s -X POST "$URL/tasks" -H 'Content-Type: application/json' -d '{}' >/dev/null
  curl -s "$URL/health" >/dev/null
  sleep 0.3
done
echo "traffic done"
