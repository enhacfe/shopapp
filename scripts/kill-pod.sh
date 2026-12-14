#!/bin/bash
# Fault tolerance demo: deletes one pod and shows Kubernetes replacing it.
DEPLOY=${1:-frontend}
POD=$(kubectl get pods -n shopapp -l app="$DEPLOY" -o jsonpath='{.items[0].metadata.name}')
echo "Pods before:"; kubectl get pods -n shopapp -l app="$DEPLOY"
echo "$(date +%T)  Deleting pod $POD (simulated crash)"
kubectl delete pod "$POD" -n shopapp --wait=false
for i in $(seq 1 12); do
  sleep 5
  echo "--- $(date +%T)"; kubectl get pods -n shopapp -l app="$DEPLOY"
done
echo "Application check:"; curl -s "http://$(minikube ip):30080/health"; echo
