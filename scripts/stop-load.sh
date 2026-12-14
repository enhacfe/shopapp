#!/bin/bash
kubectl delete pod -n shopapp -l purpose=load-test
echo "Load stopped. Replicas will drop back after the 60 s stabilisation window:"
echo "  kubectl get hpa -n shopapp -w"
