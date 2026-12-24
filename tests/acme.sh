#!/usr/bin/env bash
# Cek jalur sertifikat Let's Encrypt pakai Pebble (server ACME untuk testing).
# Yang diuji: pod pengecek domain dari cert-manager bisa jalan di namespace mahasiswa
# walaupun ada redirect https, kuota, NetworkPolicy, dan aturan digest.
set -euo pipefail
cd "$(dirname "$0")/.."

kubectl apply -f - <<'YAML'
apiVersion: v1
kind: Namespace
metadata: { name: pebble }
---
apiVersion: v1
kind: ConfigMap
metadata: { name: pebble, namespace: pebble }
data:
  config.json: |
    {"pebble": {
      "listenAddress": "0.0.0.0:14000", "managementListenAddress": "0.0.0.0:15000",
      "certificate": "test/certs/localhost/cert.pem", "privateKey": "test/certs/localhost/key.pem",
      "httpPort": 80, "tlsPort": 443, "externalAccountBindingRequired": false}}
---
apiVersion: apps/v1
kind: Deployment
metadata: { name: pebble, namespace: pebble }
spec:
  selector: { matchLabels: { app: pebble } }
  template:
    metadata: { labels: { app: pebble } }
    spec:
      containers:
        - name: pebble
          image: ghcr.io/letsencrypt/pebble:2.10.3
          args: [-config, /config/config.json]
          env:
            - { name: PEBBLE_VA_NOSLEEP, value: "1" }
          volumeMounts: [{ name: config, mountPath: /config }]
      volumes: [{ name: config, configMap: { name: pebble } }]
---
apiVersion: v1
kind: Service
metadata: { name: pebble, namespace: pebble }
spec:
  selector: { app: pebble }
  ports: [{ port: 14000 }]
YAML
kubectl -n pebble rollout status deploy/pebble --timeout=2m

# Dari dalam cluster, domain lokal diarahkan ke Traefik, seperti DNS asli nanti.
ip=$(kubectl -n kube-system get svc traefik -o jsonpath='{.spec.clusterIP}')
kubectl -n kube-system create configmap coredns-custom --dry-run=client -o yaml --from-literal=lokal.override="
template IN A 127.0.0.1.sslip.io {
  answer \"{{ .Name }} 5 IN A $ip\"
}" | kubectl apply -f -
kubectl -n kube-system rollout restart deploy/coredns
kubectl -n kube-system rollout status deploy/coredns --timeout=2m

# Pakai ClusterIssuer dari chart, cuma alamat servernya yang diganti.
kubectl -n argocd patch application platform --type merge -p '{"spec":{"syncPolicy":{"automated":null}}}'
helm template platform cluster/platform -s templates/cert-manager.yaml \
  --set tls.issuer=letsencrypt --set tls.email=tes@contoh.id |
  yq 'select(.kind == "ClusterIssuer") | .spec.acme.server = "https://pebble.pebble.svc:14000/dir" | .spec.acme.skipTLSVerify = true' |
  kubectl replace -f -
kubectl wait clusterissuer/kampus --for=condition=Ready --timeout=1m

repo=$(mktemp -d)
cp examples/hello/* "$repo"
git -C "$repo" init -q -b "$GITHUB_REF_NAME"
git -C "$repo" config remote.origin.url "https://github.com/$GITHUB_REPOSITORY"
(cd "$repo" && kampus init --name acme --health /healthz)
APP=acme IMAGE=$IMAGE_V1 .github/actions/deploy/deploy.sh

kubectl -n app-acme wait certificate/acme-tls --for=condition=Ready --timeout=3m || {
  kubectl -n app-acme get certificate,order,challenge,ingress,pod -o wide
  kubectl -n app-acme describe challenge
  kubectl -n app-acme get events --sort-by=.lastTimestamp
  exit 1
}
# Traefik butuh beberapa detik buat memuat sertifikat baru.
for _ in $(seq 30); do
  penerbit=$(openssl s_client -connect localhost:8443 -servername acme.127.0.0.1.sslip.io </dev/null 2>/dev/null |
    openssl x509 -noout -issuer)
  if grep -q Pebble <<<"$penerbit"; then break; fi
  sleep 1
done
echo "$penerbit"
grep -q Pebble <<<"$penerbit"
kampus destroy acme --yes
echo "Sertifikat ACME terbit."
