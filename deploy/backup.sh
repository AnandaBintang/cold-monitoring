#!/usr/bin/env bash
# Cadangan harian database Smart Cold Chain (NFR-18).
#
# Membaca DATABASE_URL dari environment (mis. lewat EnvironmentFile systemd atau `set -a; . backend.env`),
# menulis dump format custom ke BACKUP_DIR, memeriksa bahwa dump bisa dibaca, lalu menghapus
# cadangan yang lebih tua dari RETENTION_DAYS. Gagal keras bila ada langkah yang gagal.
set -euo pipefail

: "${DATABASE_URL:?DATABASE_URL belum diset}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/coldchain}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"

# SQLAlchemy memakai "postgresql+psycopg://", pg_dump hanya mengenal "postgresql://".
PG_URL="${DATABASE_URL/postgresql+psycopg:/postgresql:}"

umask 077                       # dump berisi data pengiriman; hanya pemilik yang boleh membaca
mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
final="$BACKUP_DIR/coldchain-$stamp.dump"
partial="$final.partial"
trap 'rm -f "$partial"' EXIT    # jangan tinggalkan berkas setengah jadi

pg_dump --format=custom --no-owner --dbname "$PG_URL" --file "$partial"
pg_restore --list "$partial" > /dev/null     # dump rusak atau kosong terdeteksi di sini
mv "$partial" "$final"
trap - EXIT

find "$BACKUP_DIR" -maxdepth 1 -name 'coldchain-*.dump' -mtime +"$RETENTION_DAYS" -delete
echo "Cadangan selesai: $final ($(du -h "$final" | cut -f1))"
