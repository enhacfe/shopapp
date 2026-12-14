#!/bin/bash
# Removes everything the pipeline created: Kubernetes resources, monitoring, containers and images.
set -x
pkill -f "kubectl port-forward" || true

# Application resources in Kubernetes
kubectl delete hpa --all -n shopapp --ignore-not-found
kubectl delete deployments,services --all -n shopapp --ignore-not-found
kubectl delete pvc --all -n shopapp --ignore-not-found
kubectl delete secret postgres-secret -n shopapp --ignore-not-found
kubectl delete pod -n shopapp -l purpose=load-test --ignore-not-found
kubectl delete pv shopapp-postgres-pv --ignore-not-found
kubectl delete namespace shopapp --ignore-not-found

# Monitoring
kubectl delete -f monitoring/servicemonitor.yaml --ignore-not-found || true
kubectl delete -f monitoring/grafana-dashboard-configmap.yaml --ignore-not-found || true
helm uninstall monitoring -n monitoring || true
kubectl delete namespace monitoring --ignore-not-found
kubectl get crd -o name | grep monitoring.coreos.com | xargs -r kubectl delete

# Docker containers and images
docker compose -p shopapp-ci -f docker-compose.yml -f docker-compose.test.yml down -v --remove-orphans || true
docker ps -aq --filter "name=shopapp" | xargs -r docker rm -f
docker images --format '{{.Repository}}:{{.Tag}}' | grep '/shopapp-' | xargs -r docker rmi -f
docker image prune -f

echo "===== Remaining resources ====="
kubectl get all -A | grep -E 'shopapp|monitoring' || echo "No ShopApp or monitoring resources left"
docker images | grep shopapp || echo "No ShopApp images left"
