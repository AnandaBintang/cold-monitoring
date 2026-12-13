# Instruksi Copilot

Aturan lengkap ada di [AGENTS.md](../AGENTS.md) di akar repository. Baca berkas itu lebih dulu, lalu ikuti urutan baca di bagian 1.

Ringkasan yang tidak boleh terlewat: deteksi anomali hanya `Normal` atau `Anomali`; `measured_at` dan `received_at` selalu terpisah; acknowledgment hanya setelah COMMIT; tes berjalan di PostgreSQL asli; tidak ada commit kecuali diminta. Backend ada di `backend/`, dashboard di `frontend/`.
