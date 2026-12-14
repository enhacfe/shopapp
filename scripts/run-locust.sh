#!/bin/bash
# Runs Locust at three workload levels and saves the results as CSV files in load/results/.
# Usage: ./scripts/run-locust.sh [label]   e.g. "before-hpa" or "after-hpa"
LABEL=${1:-run}
HOST="http://$(minikube ip):30080"
mkdir -p load/results
for USERS in 10 50 150; do
  echo "===== $LABEL: $USERS users for 3 minutes against $HOST ====="
  locust -f load/locustfile.py --headless --host "$HOST" \
    -u "$USERS" -r 5 -t 3m --csv "load/results/${LABEL}-${USERS}users" --only-summary
  kubectl get hpa -n shopapp
  sleep 30
done
echo "Results: load/results/${LABEL}-*_stats.csv"
