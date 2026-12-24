# PRD KampusPaaS

25 Desember 2026

KampusPaaS itu semacam Heroku kecil untuk mahasiswa ITS. Push ke GitHub, lalu aplikasinya online dengan URL dan HTTPS sendiri. Di belakangnya pakai Kubernetes (k3s) di Azure. Target saya, minimal tiga orang lain bisa deploy sendiri lewat platform ini.

## Masalah dan pengguna

Waktu tugas NCC dulu saya deploy manual: bikin VM di Azure, `scp` folder project, `docker compose up`, lalu buka port 3000. Jalan sih, tapi alamatnya masih `http://IP:3000`, belum HTTPS, dan tiap bikin aplikasi baru semua langkahnya diulang.

Teman-teman yang baru belajar deploy kemungkinan mengalami hal yang sama. Ini masih dugaan, jadi di tahap 1 saya mau tanya dulu ke lima orang.

| Siapa | Butuh apa |
| --- | --- |
| Mahasiswa yang punya aplikasi | Aplikasinya online tanpa harus mengurus server |
| Admin (saya) | Menambah pengguna dan aplikasi tanpa ketik `kubectl` satu-satu |
| Asisten atau penguji lab | Bisa cek aplikasi peserta jalan atau tidak |

## Target

Semua angka di sini baru target, belum ada yang diukur.

| Yang diukur | Target | Cara cek |
| --- | --- | --- |
| Orang lain yang deploy sendiri | 3 orang | Lihat daftar pemilik aplikasi |
| Dari repo biasa sampai online | Maksimal 15 menit | Dites langsung bareng penggunanya |
| Dari push sampai versi baru online | Maksimal 5 menit (p95) | Catat waktu dari workflow mulai sampai Argo CD Healthy |
| Rollback | Maksimal 2 menit | Catat waktu dari `kampus rollback` sampai versi lama jalan |
| Satu node mati | Aplikasi dengan 2 replika tetap bisa dibuka | Dites di tahap 5 sambil dikirimi trafik pakai k6 |

## Lingkup versi 1

Versi 1 fokus ke satu hal dulu: aplikasi web yang punya `Dockerfile` bisa online lewat GitHub. Yang dikerjakan:

- Deploy dari repo GitHub publik lewat GitHub Actions
- Tiap aplikasi dapat `https://<nama>.<domain>`, sertifikatnya otomatis
- CLI `kampus` untuk daftar aplikasi, cek status, ganti environment variable, rollback, dan hapus aplikasi
- Batas CPU, memori, dan jaringan per aplikasi
- Semua konfigurasi disimpan di Git

Yang belum masuk:

| Fitur | Kapan | Alasan |
| --- | --- | --- |
| Secret, database, backup | Tahap 3 | Penyimpanan secret harus dibereskan dulu |
| Log dan metrik per aplikasi | Tahap 3 | Aksesnya harus dipisah per orang |
| Repo dan image privat | Tahap 3 | Butuh kredensial pull per orang |
| Preview per PR dan canary | Tahap 4 | Dikerjakan kalau sudah ada yang rutin rilis |
| Website portal | Setelah versi 1 | Pakai CLI dulu |

Build image di dalam cluster, aplikasi non-HTTP, dan billing tidak saya kerjakan.

## Alur deploy

Pemilik aplikasi cukup `git push`. Setelah itu urutannya begini:

```mermaid
flowchart LR
  repo[Repo aplikasi] -->|git push| gha[GitHub Actions<br/>build + scan]
  gha -->|image| ghcr[GHCR]
  gha -->|digest + token OIDC| api[API KampusPaaS]
  api -->|commit| tenants[Repo tenants]
  tenants -->|dibaca| argo[Argo CD]
  argo -->|diterapkan| app[Aplikasi]
  ghcr -->|pull| app
```

API cuma menulis ke repo tenants, sedangkan isi cluster diubah oleh Argo CD. Jadi kalau API mati, aplikasi yang sudah online tetap jalan. Yang berhenti hanya deploy versi baru.

## Fitur

P0 harus ada di versi 1. P1 dikerjakan setelah P0 jalan.

| ID | Fitur | Prioritas | Selesai kalau |
| --- | --- | --- | --- |
| F1 | `kampus init` | P0 | Aplikasi terdaftar dan file workflow muncul di repo |
| F2 | Deploy otomatis waktu push ke `main` | P0 | Versi baru online tanpa perintah tambahan |
| F3 | Cek asal deploy | P0 | Repo, branch, atau workflow lain ditolak |
| F4 | HTTPS per aplikasi | P0 | Sertifikat valid tanpa diurus manual |
| F5 | `kampus status` dan `kampus releases` | P0 | Kelihatan sehat atau tidak, URL-nya, dan riwayat rilis |
| F6 | `kampus rollback` | P0 | Image lama jalan lagi dan tercatat di Git |
| F7 | `kampus env` | P1 | Env bisa diganti. Nama seperti `DB_PASSWORD` ditolak |
| F8 | `kampus destroy` | P1 | Semua resource aplikasinya hilang |
| F9 | Tambah pengguna | P1 | Admin cukup pakai CLI |
| F10 | Daftar semua aplikasi | P1 | Admin bisa lihat lewat `kampus apps --all` |

## Keamanan

Penggunanya menjalankan kode sendiri di cluster yang dipakai bareng, jadi aplikasi mereka saya anggap tidak bisa dipercaya.

| Yang dikhawatirkan | Yang dilakukan | Yang belum tertangani |
| --- | --- | --- |
| Repo lain deploy ke aplikasi orang | Cek token OIDC dari GitHub: ID repo, branch, dan workflow-nya ([daftar klaim](https://docs.github.com/en/actions/reference/security/oidc)) | Akun GitHub pemiliknya dibobol |
| Scan keamanan dilewati | Deploy cuma diterima dari workflow punya platform, di dalamnya ada Trivy | Celah yang belum dikenal Trivy |
| Satu aplikasi makan semua resource | Kuota CPU, memori, dan pod per namespace | Bandwidth masih dipakai bareng |
| Aplikasi mengakses aplikasi lain atau metadata Azure | NetworkPolicy | Akses keluar ke internet masih terbuka |
| Image diganti setelah discan | Image wajib pakai digest | Tanda tangan image baru ada di tahap 4 |
| Keluar dari container | Pod Security `restricted`, jadi bukan root dan tanpa capability | Kernel masih dipakai bareng |

Isolasi per namespace tidak sekuat VM sendiri-sendiri. Makanya versi 1 cuma dibuka untuk orang yang saya kenal.

## Tool yang dipakai

Semua perubahan lewat Git. API menulis ke repo tenants, lalu Argo CD yang menerapkan ke cluster.

| Bagian | Dipakai | Kenapa | Alternatif |
| --- | --- | --- | --- |
| Kubernetes | k3s | Ringan, Traefik dan NetworkPolicy sudah termasuk | AKS, tapi saya mau belajar mengurus cluster sendiri |
| Node | 1 untuk harian, 3 waktu uji | Hemat kredit. etcd minimal 3 node | 3 node nyala terus |
| Ingress | Traefik | Sudah bawaan k3s | ingress-nginx, tapi [maintenance-nya berhenti Maret 2026](https://www.kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/) |
| Deploy ke cluster | Argo CD dan ApplicationSet | Satu file per aplikasi, perubahan manual dikembalikan otomatis | API langsung `kubectl apply`, tapi butuh hak tulis ke cluster |
| Penyimpanan | Repo Git | Riwayat dan rollback sudah dapat dari Git | PostgreSQL, tapi nambah satu lagi yang harus di-backup |
| Login dari Actions | OIDC GitHub | Tidak perlu simpan token di repo mahasiswa | Token per repo, gampang bocor |
| Build image | GitHub Actions | Kode orang tidak dibuild di cluster | BuildKit di cluster, butuh akses privileged |
| Aturan cluster | Pod Security dan ValidatingAdmissionPolicy | Sudah bawaan Kubernetes | Kyverno, menyusul di tahap 4 |

Uji tiga node butuh 6 vCPU karena [server k3s minimal 2 core](https://docs.k3s.io/installation/requirements). Azure for Students [kabarnya dibatasi 4 vCPU](https://techcommunity.microsoft.com/discussions/microsoft-learn-for-educators/sku-quota-and-policy-restrictions-on-azure-for-students-and-free-subscriptions/4525160), jadi kuotanya harus dicek sebelum tahap 5.

## Tahapan

Perkiraan saya 10 minggu kalau dikerjakan sambil kuliah. Di akhir tahap 2 sudah bisa dipamerkan.

| Tahap | Minggu | Isi | Boleh lanjut kalau |
| --- | --- | --- | --- |
| 1. Cluster hidup | 1–2 | Terraform, k3s, Argo CD, satu aplikasi contoh | Contoh online lewat Argo CD, lima calon pengguna sudah ditanya |
| 2. Versi 1 | 3–5 | API, CLI, HTTPS, workflow GitHub, batas resource | Tiga orang lain deploy sendiri |
| 3. Data dan log | 6–7 | Secret, database, backup, log, metrik | Backup berhasil dipulihkan |
| 4. Rilis aman | 8–9 | Preview per PR, canary, rollback otomatis | Versi rusak batal tanpa disentuh |
| 5. Uji gangguan | 10 | Matikan node, uji beban k6, postmortem | Laporan uji dan demo terbit |

## Risiko

Yang paling saya khawatirkan, platformnya jadi tapi tidak ada yang pakai.

| Risiko | Rencana |
| --- | --- |
| Tidak ada yang pakai | Cari tiga calon pengguna dari tahap 1 |
| Kebanyakan fitur | Tahap 3 tidak dimulai sebelum tiga orang berhasil deploy |
| Kredit Azure habis | Develop di laptop pakai k3d, di Azure cukup 1 node, `terraform destroy` setelah demo |
| Kuota vCPU kurang | Cek dari awal. Kalau tidak cukup, uji multi-node di k3d |
| Kena limit Let's Encrypt, [50 sertifikat per domain per 7 hari](https://letsencrypt.org/docs/rate-limits/) | Ganti ke sertifikat wildcard sebelum dipakai satu kelas |
| GitHub down | Aplikasi yang sudah online tetap jalan, deploy ditunda |

## Yang belum diputuskan

- [ ] Beli domain sendiri atau minta subdomain ITS?
- [ ] Pakai langganan Azure yang mana, dan kuota vCPU-nya berapa?
- [ ] Siapa tiga pengguna pertamanya?
- [ ] Boleh tidak aplikasi mahasiswa dibuka ke internet? Tanya lab dulu
- [ ] Siapa yang pegang akses admin kalau saya lagi tidak bisa?
