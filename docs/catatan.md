# Catatan masalah

Masalah yang ketemu waktu uji e2e, supaya tidak perlu dicari ulang.

## Aplikasi baru telat muncul sampai 3 menit

**Gejala.** Kadang deploy pertama langsung jalan, kadang diam di "menunggu Argo CD" sampai 3 menit.

**Sebab.** Di log API ada `webhook ...:7000 gagal: Connection refused`. Ternyata ApplicationSet controller nyala lebih dulu dari `argocd-server`, padahal `server.secretkey` baru dibuat oleh `argocd-server`. Controller-nya gagal membuat webhook handler dan tidak pernah mencoba lagi, jadi yang jalan cuma pengecekan rutin tiap 3 menit.

**Perbaikan.** `cluster/bootstrap.sh` me-restart controller itu setelah Argo CD terpasang. Pengecekan rutinnya juga dipercepat jadi 60 detik buat cadangan.

## Sertifikat Let's Encrypt tidak pernah terbit

**Gejala.** Aplikasinya jalan, tapi HTTPS-nya masih pakai sertifikat bawaan Traefik.

**Sebab.** Untuk membuktikan kepemilikan domain, cert-manager membuat Service sementara di namespace aplikasi. Tipe defaultnya NodePort, sedangkan kuota namespace mahasiswa melarang NodePort.

**Perbaikan.** `serviceType: ClusterIP` di ClusterIssuer. Sekarang dicek terus oleh `tests/acme.sh`, pakai Pebble sebagai pengganti Let's Encrypt.

## Status tidak pernah jadi "online"

**Gejala.** Pod sudah jalan dan Argo CD bilang Healthy, tapi `kampus status` tetap "proses".

**Sebab.** API mencocokkan image yang dideploy dengan `status.summary.images` di Application, dan isinya kosong. Argo CD menyembunyikan resource yang jenisnya tidak didaftarkan di AppProject, termasuk Pod dan ReplicaSet yang dibuat Deployment.

**Perbaikan.** Pod dan ReplicaSet ditambahkan ke `namespaceResourceWhitelist`.
