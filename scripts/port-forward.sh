#!/bin/bash
# Makes the app, Grafana and Prometheus reachable at http://<EC2-IP>:5000 / :3000 / :9090
pkill -f "kubectl port-forward" || true
sleep 1
nohup kubectl port-forward --address 0.0.0.0 -n shopapp svc/frontend 5000:5000 > /tmp/pf-frontend.log 2>&1 &
nohup kubectl port-forward --address 0.0.0.0 -n monitoring svc/monitoring-grafana 3000:80 > /tmp/pf-grafana.log 2>&1 &
nohup kubectl port-forward --address 0.0.0.0 -n monitoring svc/monitoring-kube-prometheus-prometheus 9090:9090 > /tmp/pf-prometheus.log 2>&1 &
sleep 3
echo "App:        http://<EC2-IP>:5000"
echo "Grafana:    http://<EC2-IP>:3000   (admin / admin123)"
echo "Prometheus: http://<EC2-IP>:9090"
