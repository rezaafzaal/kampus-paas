# Cara pasang

## Di laptop

Butuh Docker, [k3d](https://k3d.io), kubectl, helm, git, dan uv. Di Windows jalankan dari WSL.

```bash
scripts/lokal.sh
```

Script ini membuat cluster k3d, memasang Argo CD, lalu menjalankan API. Gitea dipakai sebagai pengganti GitHub, jadi tidak perlu akun apa-apa. Setelah selesai:

```bash
export KAMPUS_INSECURE=1   # sertifikatnya self-signed
uv tool install ./cli
kampus login https://api.127.0.0.1.sslip.io:8443 --token kps_admin_lokal
```

Buang cluster-nya dengan `scripts/lokal.sh hapus`.

## Di Azure

Siapkan domain dulu. Subdomain juga bisa, asal bisa menambah record DNS.

**1. Buat VM**

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars   # isi subscription_id dan admin_cidr
terraform init
terraform apply
terraform output -raw inventory > ../ansible/inventory.yml
```

Defaultnya 1 node. Untuk 3 node isi `node_count = 3`, tapi cek kuota dulu karena butuh 6 vCPU.

**2. Arahkan domain**

Tambahkan record A `*.apps.contoh.id` ke hasil `terraform output public_ip`.

**3. Pasang k3s**

```bash
cd ../ansible
uvx --from ansible-core ansible-playbook site.yml
export KUBECONFIG=$PWD/kubeconfig
kubectl get nodes
```

**4. Isi domain**

Ganti `domain` dan `tls.email` di `cluster/platform/values-azure.yaml`, lalu commit dan push. Argo CD membaca file ini dari GitHub.

**5. Pasang platform**

```bash
gh repo create kampus-tenants --private --add-readme
cluster/secrets.sh <user>/kampus-tenants
cluster/bootstrap.sh azure
```

Simpan token admin yang muncul. Tunggu beberapa menit sampai semuanya `Healthy`:

```bash
kubectl -n argocd get applications
```

**6. Tambah pengguna**

```bash
kampus login https://api.<domain>
kampus user add budi
```

Kirim token yang muncul ke orangnya. Token cuma tampil sekali.

## Memperbarui API

Workflow `image` membuat image baru tiap ada perubahan di `api/`. Digest-nya ada di ringkasan workflow. Salin ke `api.image` di `cluster/platform/values.yaml`, lalu push.

## Mematikan

```bash
cd infra/terraform && terraform destroy
```

Repo `kampus-tenants` tidak ikut terhapus. Kalau platform dipasang lagi dengan repo yang sama, semua aplikasi balik sendiri.

## Buka Argo CD

Argo CD tidak dibuka ke internet.

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d
kubectl -n argocd port-forward svc/argocd-server 8081:80
```

Buka http://localhost:8081, user-nya `admin`.
