#!/usr/bin/env bash
# Butuh APP, API, IMAGE, dan permission id-token: write.
set -euo pipefail

gagal() {
  echo "::error::$1"
  exit 1
}

# Token OIDC umurnya cuma beberapa menit, jadi diminta ulang tiap request.
minta() {
  local token
  token=$(curl -sSf -H "Authorization: Bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" \
    "$ACTIONS_ID_TOKEN_REQUEST_URL&audience=kampus-paas" | jq -r .value)
  curl -sS --fail-with-body ${KAMPUS_INSECURE:+--insecure} \
    -H "Authorization: Bearer $token" -H "Content-Type: application/json" "$@"
}

data=$(jq -n --arg image "$IMAGE" --arg commit "$GITHUB_SHA" '{image: $image, commit: $commit}')
hasil=$(minta -X POST "$API/v1/apps/$APP/deploys" -d "$data") ||
  gagal "Deploy ditolak: $(jq -r '.detail' <<<"$hasil" 2>/dev/null || echo "$hasil")"
rilis=$(jq .release <<<"$hasil")
url=$(jq -r .url <<<"$hasil")
echo "Rilis v$rilis terkirim, menunggu online di $url"

for _ in $(seq 60); do
  sleep 5
  app=$(minta "$API/v1/apps/$APP") || continue
  if [ "$(jq .release <<<"$app")" -gt "$rilis" ]; then
    echo "Sudah ada rilis yang lebih baru, berhenti menunggu"
    exit 0
  fi
  state=$(jq -r .status.state <<<"$app")
  pesan=$(jq -r .status.message <<<"$app")
  echo "$state $pesan"
  case $state in
    online)
      echo "Online: $url"
      echo "### [$url]($url) online, rilis v$rilis" >>"${GITHUB_STEP_SUMMARY:-/dev/null}"
      exit 0
      ;;
    gagal) gagal "Aplikasi tidak bisa jalan: $pesan. Cek port dan health path di 'kampus status $APP'" ;;
  esac
done
gagal "Sudah 5 menit belum online"
