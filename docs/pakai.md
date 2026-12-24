# Cara pakai

Untuk mahasiswa yang mau deploy aplikasi. Yang dibutuhkan:

- Repo GitHub publik yang punya `Dockerfile` di folder paling atas
- Token dari admin
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

## Pasang CLI

```bash
uv tool install "git+https://github.com/rezaafzaal/kampus-paas#subdirectory=cli"
kampus login https://api.<domain>
```

## Deploy pertama

Jalankan di folder repo:

```bash
kampus init
git add .github && git commit -m "deploy ke kampus" && git push
```

`kampus init` mendaftarkan aplikasinya dan membuat `.github/workflows/kampus.yml`. Setelah di-push, lihat prosesnya di tab Actions. Kalau sudah hijau, aplikasinya online di `https://<nama>.<domain>`.

Berikutnya cukup `git push` seperti biasa.

## Perintah lain

| Perintah | Gunanya |
| --- | --- |
| `kampus status` | Lihat aplikasinya jalan atau tidak |
| `kampus releases` | Riwayat rilis |
| `kampus rollback` | Balik ke rilis sebelumnya, atau `--to 3` untuk rilis tertentu |
| `kampus env set NODE_ENV=production` | Isi environment variable |
| `kampus env unset NODE_ENV` | Hapus environment variable |
| `kampus open` | Buka di browser |
| `kampus destroy <nama>` | Hapus aplikasi |

## Yang perlu diperhatikan

- Aplikasi harus mendengarkan di port yang ada di `EXPOSE`. Port itu juga dikirim lewat env `PORT`.
- Container tidak jalan sebagai root (UID-nya 10001). Image `nginx` biasa tidak akan jalan, pakai `nginxinc/nginx-unprivileged`.
- File yang ditulis di dalam container hilang tiap kali restart.
- Jangan simpan password di env. Env disimpan di Git, dan CLI akan menolak nama seperti `DB_PASSWORD`. Penyimpanan secret baru ada di tahap 3.
- Jatah plan `nano`: 0,25 CPU, 256 MB memori, 1 replika. Kalau kurang, bilang ke admin.

## Kalau gagal

**Deploy ditolak.** Pesannya ada di log Actions. Biasanya karena push dari branch lain, atau repo-nya beda dari yang didaftarkan.

**Scan gagal.** Trivy menemukan celah CRITICAL yang sudah ada perbaikannya. Naikkan versi base image di `Dockerfile`, lalu push lagi.

**Aplikasi tidak bisa jalan.** Coba dulu di laptop dengan kondisi yang sama:

```bash
docker build -t coba . && docker run --rm --user 10001 -e PORT=3000 -p 3000:3000 coba
```
