#!/bin/bash
# Calls the app twice a second and prints the HTTP status and version.
# Run it during a rolling update or pod deletion to show there is no downtime. Ctrl+C to stop.
URL="http://$(minikube ip):30080/health"
ok=0; fail=0
trap 'echo; echo "Successful: $ok   Failed: $fail"; exit' INT
while true; do
  out=$(curl -s -m 2 -w ' HTTP %{http_code}' "$URL")
  if [[ "$out" == *"HTTP 200"* ]]; then ok=$((ok+1)); else fail=$((fail+1)); fi
  echo "$(date +%T)  $out"
  sleep 0.5
done
