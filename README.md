# KampusPaaS

[![ci](https://github.com/rezaafzaal/kampus-paas/actions/workflows/ci.yml/badge.svg)](https://github.com/rezaafzaal/kampus-paas/actions/workflows/ci.yml)
[![e2e](https://github.com/rezaafzaal/kampus-paas/actions/workflows/e2e.yml/badge.svg)](https://github.com/rezaafzaal/kampus-paas/actions/workflows/e2e.yml)

Heroku kecil untuk mahasiswa ITS. Push ke GitHub, aplikasinya online dengan URL dan HTTPS sendiri.

Awalnya dari tugas NCC. Tiap deploy saya harus bikin VM, `scp` folder, `docker compose up`, lalu buka port, dan alamatnya masih `http://IP:3000`. Di sini cukup:

```bash
kampus init
git push
```

## Cara kerja

```mermaid
flowchart LR
  repo[Repo aplikasi] -->|git push| gha[GitHub Actions<br/>build + scan]
  gha -->|image| ghcr[GHCR]
  gha -->|digest + token OIDC| api[API]
  api -->|commit| tenants[Repo tenants]
  tenants -->|dibaca| argo[Argo CD]
  argo -->|diterapkan| app[Aplikasi di k3s]
  ghcr -->|pull| app
```

1. Workflow di repo mahasiswa memanggil `deploy.yml` dari repo ini: build image, scan pakai Trivy, push ke GHCR.
2. API mengecek token OIDC dari GitHub. Repo, branch, dan workflow-nya harus cocok dengan yang didaftarkan.
3. Kalau cocok, API menulis image barunya ke `apps/<nama>/app.yaml` di repo tenants.
4. Argo CD melihat commit itu dan memperbarui aplikasinya. Pod lama baru dimatikan setelah yang baru siap.

Rollback juga cuma commit: image lama ditulis lagi sebagai rilis baru.

## Coba di laptop

Butuh Docker, [k3d](https://k3d.io), kubectl, helm, dan uv.

```bash
scripts/lokal.sh
export KAMPUS_INSECURE=1
uv tool install ./cli
kampus login https://api.127.0.0.1.sslip.io:8443 --token kps_admin_lokal
```

Untuk pasang di Azure lihat [docs/pasang.md](docs/pasang.md). Untuk yang mau deploy aplikasi lihat [docs/pakai.md](docs/pakai.md).

## Isi repo

| Folder | Isi |
| --- | --- |
| `infra/terraform` | VM, jaringan, dan load balancer di Azure |
| `infra/ansible` | Pasang k3s |
| `cluster` | Argo CD, cert-manager, aturan image, dan daftar aplikasi |
| `charts/app` | Helm chart yang dipakai semua aplikasi mahasiswa |
| `api` | API (FastAPI). Datanya di repo Git, tidak pakai database |
| `cli` | Perintah `kampus` |
| `.github/workflows/deploy.yml` | Workflow yang dipanggil dari repo mahasiswa |
| `tests` | Test chart dan uji e2e |

## Keamanan

Semua aplikasi jalan di cluster yang sama, jadi batasnya dibuat dari awal:

- Tidak ada token deploy di repo mahasiswa, pakai token OIDC yang umurnya beberapa menit ([auth.py](api/kampus_api/auth.py))
- API tidak punya hak tulis ke cluster, cuma bisa baca status dari Argo CD ([api.yaml](cluster/platform/templates/api.yaml))
- Image tanpa digest ditolak cluster ([image-policy.yaml](cluster/platform/templates/image-policy.yaml))
- Aplikasi tidak bisa mengakses aplikasi lain, API, atau metadata Azure ([network-policy.yaml](charts/app/templates/network-policy.yaml))
- Container tidak jalan sebagai root, dan tiap namespace punya kuota

Isolasinya masih per namespace dengan kernel yang sama, jadi platform ini cuma untuk orang yang dikenal admin.

## Hasil uji

Tiap push ke `main`, platformnya dipasang dari nol di k3d lalu diuji: deploy pakai token OIDC asli, ganti versi, rollback, isolasi jaringan, dan sertifikat. Angka dari run 25 Desember 2026, dihitung sejak API menerima deploy (belum termasuk build image):

| Yang diuji | Hasil |
| --- | --- |
| Deploy pertama sampai online | 11 detik |
| Ganti versi | 10 detik, 83 request selama pergantian dan tidak ada yang gagal |
| Rollback | 7 detik |

Masalah yang ketemu selama uji ada di [docs/catatan.md](docs/catatan.md).

## Status

Rencana lengkapnya di [docs/PRD.md](docs/PRD.md).

- [x] Kode tahap 1: Terraform, k3s, Argo CD
- [x] Kode tahap 2: API, CLI, HTTPS, batas resource
- [ ] Dipasang di Azure
- [ ] Dicoba tiga orang lain
- [ ] Tahap 3: secret, database, log
- [ ] Tahap 4: preview per PR, canary
- [ ] Tahap 5: uji node mati
