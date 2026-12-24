#!/usr/bin/env bash
# Jalankan semuanya di laptop. Butuh docker, k3d, kubectl, helm, git.
#
#   scripts/lokal.sh         pasang, atau perbarui kalau sudah ada
#   scripts/lokal.sh hapus   buang cluster-nya
set -euo pipefail
cd "$(dirname "$0")/.."

ADMIN_TOKEN=${ADMIN_TOKEN:-kps_admin_lokal}
GITEA=kampus:kampus12345

if [ "${1:-}" = hapus ]; then
  exec k3d cluster delete kampus
fi

langkah() { printf '\n== %s\n' "$1"; }

langkah "Cluster k3d"
k3d cluster list kampus >/dev/null 2>&1 || k3d cluster create --config cluster/lokal/k3d.yaml
kubectl config use-context k3d-kampus >/dev/null

langkah "Image API"
docker build --quiet --tag kampus-api:lokal api
k3d image import --cluster kampus kampus-api:lokal

langkah "Gitea"
kubectl apply -f cluster/lokal/gitea.yaml
kubectl -n gitea rollout status deploy/gitea --timeout=5m
kubectl -n gitea exec deploy/gitea -- gitea admin user create \
  --username "${GITEA%:*}" --password "${GITEA#*:}" --email kampus@localhost \
  --must-change-password=false 2>/dev/null || true

kubectl -n gitea port-forward svc/gitea 3030:3000 >/dev/null &
trap 'kill %1' EXIT
until curl -sf http://localhost:3030/api/healthz >/dev/null; do sleep 1; done
url=http://$GITEA@localhost:3030/kampus

# Perubahan yang belum di-commit ikut kebawa.
isi=$(git stash create)
commit() { git -c user.name=lokal -c user.email=lokal@localhost commit-tree "$1" -m "$2"; }
git push --quiet --force "$url/kampus-paas.git" "$(commit "${isi:-HEAD}^{tree}" lokal):refs/heads/main"
if ! git ls-remote --exit-code "$url/tenants.git" main >/dev/null 2>&1; then
  git push --quiet "$url/tenants.git" "$(commit "$(git mktree </dev/null)" awal):refs/heads/main"
fi

langkah "Secret"
kubectl create namespace kampus-system --dry-run=client -o yaml | kubectl apply -f -
kubectl -n kampus-system create secret generic kampus-api --dry-run=client -o yaml \
  --from-literal=KAMPUS_ADMIN_TOKEN_SHA256="$(printf %s "$ADMIN_TOKEN" | sha256sum | cut -d' ' -f1)" \
  --from-literal=KAMPUS_TENANTS_AUTH="$GITEA" | kubectl apply -f -

langkah "Argo CD dan platform"
cluster/bootstrap.sh lokal
kubectl -n argocd annotate application platform argocd.argoproj.io/refresh=normal --overwrite
kubectl -n argocd wait application/platform --for=jsonpath='{.status.sync.status}'=Synced --timeout=10m
kubectl -n argocd wait application/platform --for=jsonpath='{.status.health.status}'=Healthy --timeout=10m
kubectl -n kampus-system rollout restart deploy/kampus-api
kubectl -n kampus-system rollout status deploy/kampus-api --timeout=3m

cat <<SELESAI

Jadi. Coba:
  export KAMPUS_INSECURE=1
  uv tool install ./cli
  kampus login https://api.127.0.0.1.sslip.io:8443 --token $ADMIN_TOKEN
SELESAI
