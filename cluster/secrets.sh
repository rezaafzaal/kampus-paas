#!/usr/bin/env bash
# Dijalankan sekali sebelum bootstrap: kunci SSH untuk repo tenants dan token admin.
# Butuh kubectl yang sudah mengarah ke cluster dan gh yang sudah login.
#
#   gh repo create kampus-tenants --private --add-readme
#   cluster/secrets.sh rezaafzaal/kampus-tenants
set -euo pipefail

repo=${1:?"pakai: $0 <user>/kampus-tenants"}
kerja=$(mktemp -d)
trap 'rm -rf "$kerja"' EXIT

simpan() { kubectl create --dry-run=client -o yaml "$@" | kubectl apply -f -; }

ssh-keygen -q -t ed25519 -N '' -C kampus-paas -f "$kerja/key"
gh repo deploy-key add "$kerja/key.pub" --repo "$repo" --title kampus-paas --allow-write
gh api meta --jq '.ssh_keys[] | "github.com " + .' >"$kerja/known_hosts"

simpan namespace argocd
simpan namespace kampus-system

# Dibaca Argo CD
simpan secret generic tenants-repo -n argocd \
  --from-literal=type=git \
  --from-literal=url="git@github.com:$repo.git" \
  --from-file=sshPrivateKey="$kerja/key"
kubectl -n argocd label secret tenants-repo argocd.argoproj.io/secret-type=repository --overwrite

# Dibaca API
token=kps_$(openssl rand -hex 32)
simpan secret generic kampus-tenants-ssh -n kampus-system \
  --from-file=key="$kerja/key" --from-file=known_hosts="$kerja/known_hosts"
simpan secret generic kampus-api -n kampus-system \
  --from-literal=KAMPUS_ADMIN_TOKEN_SHA256="$(printf %s "$token" | sha256sum | cut -d' ' -f1)" \
  --from-literal=GIT_SSH_COMMAND="ssh -i /ssh/key -o IdentitiesOnly=yes -o UserKnownHostsFile=/ssh/known_hosts -o StrictHostKeyChecking=yes"

echo
echo "Token admin, simpan baik-baik karena cuma muncul sekali:"
echo "$token"
