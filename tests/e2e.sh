#!/usr/bin/env bash
# Uji dari ujung ke ujung: daftar, deploy, rollback, isolasi, hapus.
# Dijalankan di GitHub Actions setelah scripts/lokal.sh, karena butuh token OIDC asli.
# IMAGE_V1 dan IMAGE_V2 = image examples/hello di ghcr.io, lengkap dengan digest.
set -euo pipefail
cd "$(dirname "$0")/.."

export KAMPUS_INSECURE=1
API=https://api.127.0.0.1.sslip.io:8443
URL=https://hello.127.0.0.1.sslip.io:8443
export API APP=hello

uji() { printf '\n-- %s\n' "$1"; }
salah() { echo "GAGAL: $1" >&2; exit 1; }
versi() { curl -sSk --max-time 5 "$URL" | jq -r .versi; }
tunggu_versi() {
  local mulai=$SECONDS
  until [ "$(versi 2>/dev/null)" = "$1" ]; do
    [ $((SECONDS - mulai)) -lt 180 ] || salah "versi $1 tidak muncul"
    sleep 1
  done
  echo "versi $1 online setelah $((SECONDS - mulai)) detik"
}
di_pod() { kubectl -n app-hello exec deploy/hello -- "$@"; }

uji "admin nambah user, user login"
kampus login $API --token "${ADMIN_TOKEN:-kps_admin_lokal}"
token=$(kampus user add budi)
kampus login $API --token "$token"

uji "kampus init di repo mahasiswa"
repo=$(mktemp -d)
cp examples/hello/* "$repo"
git -C "$repo" init -q -b "$GITHUB_REF_NAME"
git -C "$repo" config remote.origin.url "https://github.com/$GITHUB_REPOSITORY"
(cd "$repo" && kampus init --name hello --health /healthz && kampus status)

uji "deploy pertama pakai token OIDC"
IMAGE=$IMAGE_V1 .github/actions/deploy/deploy.sh
tunggu_versi 1
curl -sSk "$URL"

uji "deploy kedua, aplikasinya tidak boleh sempat mati"
(while true; do
  curl -sSk --max-time 5 -o /dev/null -w '%{http_code}\n' "$URL"
  sleep 0.2
done) >/tmp/cek.log 2>&1 &
cek=$!
IMAGE=$IMAGE_V2 .github/actions/deploy/deploy.sh
tunggu_versi 2
sleep 10
kill $cek
sort /tmp/cek.log | uniq -c
if grep -q -v '^200$' /tmp/cek.log; then salah "ada request yang gagal waktu ganti versi"; fi

uji "rollback"
kampus rollback hello
tunggu_versi 1
kampus releases hello

uji "ganti env"
kampus env set PESAN="dari e2e" --app hello
until [ "$(curl -sSk "$URL" | jq -r .pesan)" = "dari e2e" ]; do sleep 1; done
curl -sSk "$URL"

uji "http dialihkan ke https"
curl -sS -o /dev/null -w '%{http_code} %{redirect_url}\n' http://hello.127.0.0.1.sslip.io:8080 | grep "^30. https"

uji "isolasi jaringan"
di_pod wget -qO- -T5 https://api.github.com/zen && echo
api_pod=$(kubectl -n kampus-system get pod -l app.kubernetes.io/name=kampus-api -o jsonpath='{.items[0].status.podIP}')
for alamat in "http://$api_pod:8000/healthz" http://argocd-server.argocd.svc https://kubernetes.default.svc http://169.254.169.254/; do
  if di_pod wget -qO- -T3 --no-check-certificate "$alamat" >/dev/null 2>&1; then
    salah "$alamat bisa diakses dari aplikasi mahasiswa"
  fi
  echo "$alamat tertutup"
done

uji "image tanpa digest dan pod root ditolak cluster"
kubectl -n app-hello run coba --image=ghcr.io/budi/hello:latest --dry-run=server && salah "pod-nya malah diterima"

uji "orang lain tidak bisa pakai aplikasi budi"
kampus login $API --token "${ADMIN_TOKEN:-kps_admin_lokal}" >/dev/null
ani=$(kampus user add ani)
KAMPUS_URL=$API KAMPUS_TOKEN=$ani kampus status hello && salah "ani bisa lihat aplikasi budi"

uji "hapus aplikasi"
kampus destroy hello --yes
kubectl wait --for=delete namespace/app-hello --timeout=120s

echo
echo "Semua lolos."
