import http from "node:http";
import os from "node:os";

const { PORT = 3000, VERSI = "1", PESAN = "Halo dari KampusPaaS" } = process.env;

const server = http.createServer((req, res) => {
  if (req.url === "/healthz") {
    res.end("ok");
    return;
  }
  res.setHeader("content-type", "application/json");
  res.end(JSON.stringify({ pesan: PESAN, versi: VERSI, pod: os.hostname() }) + "\n");
});

server.listen(PORT, () => console.log(`jalan di port ${PORT}`));

// Kubernetes kirim SIGTERM waktu ganti versi. Selesaikan dulu request yang masih jalan.
process.on("SIGTERM", () => server.close(() => process.exit(0)));
