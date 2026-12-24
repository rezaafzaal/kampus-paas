#!/usr/bin/env bash
# Pasang Argo CD, lalu serahkan sisanya ke Argo CD.
# Pakai: cluster/bootstrap.sh azure
set -euo pipefail

env=${1:?"pakai: $0 <azure|lokal>"}
cd "$(dirname "$0")"

helm upgrade --install argocd argo-cd \
  --repo https://argoproj.github.io/argo-helm \
  --version 10.20.14 \
  --namespace argocd --create-namespace \
  --values argocd-values.yaml \
  --wait --timeout 10m

kubectl apply -f "root-$env.yaml"
