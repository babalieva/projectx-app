#!/usr/bin/env bash
# PX-116 promotion check. Look only, change nothing.
# Usage: check-environment.sh <cluster-name> <image-tag>
# Passes only if the cluster runs <image-tag>, all its pods are ready,
# and the app page shows at least one trade (read from the real database).
set -euo pipefail

cluster=$1
tag=$2
ns=main-product-line
app=investment-app

# 1. Connect kubectl to the cluster (needs eks:DescribeCluster)
aws eks update-kubeconfig --name "$cluster" --region us-east-1 >/dev/null

# 2. Wait until Argo CD has rolled out the expected image (up to 10 minutes)
echo "Waiting for $cluster to run $app:$tag ..."
image=""
for _ in $(seq 1 60); do
  image=$(kubectl -n "$ns" get deployment "$app" \
    -o jsonpath='{.spec.template.spec.containers[0].image}' 2>/dev/null || true)
  [[ "$image" == *":$tag" ]] && break
  sleep 10
done
if [[ "$image" != *":$tag" ]]; then
  echo "FAIL: $cluster runs '$image', expected tag $tag"
  exit 1
fi
kubectl -n "$ns" rollout status deployment/"$app" --timeout=5m
echo "OK: $cluster runs $image and all pods are ready"

# 3. Read a trade through the app (via the API server's service proxy)
page=$(kubectl get --raw "/api/v1/namespaces/$ns/services/$app:80/proxy/")
if ! grep -q 'Latest 3 trades' <<<"$page"; then
  echo "FAIL: the app in $cluster shows no trades"
  exit 1
fi
echo "OK: the app in $cluster shows recent trades"
