#!/bin/bash
# Gradually increases load on product-service to trigger the HPA.
# Adds one load-generator pod every 60 seconds (default: up to 4).
# Watch in another terminal:   kubectl get hpa -n shopapp -w     and     kubectl get pods -n shopapp -w
MAX=${1:-4}
for i in $(seq 1 "$MAX"); do
  echo "$(date +%T)  Starting load generator $i of $MAX"
  kubectl run "load-$i" -n shopapp --image=busybox:1.36 --restart=Never --labels=purpose=load-test -- \
    /bin/sh -c "while true; do wget -q -O- 'http://product-service:5001/api/cpu?n=20000' > /dev/null; done"
  kubectl get hpa -n shopapp
  sleep 60
done
echo "Load is at maximum. Run ./scripts/stop-load.sh to stop it and watch the pods scale back down."
