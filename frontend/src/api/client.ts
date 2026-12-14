import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];

const BASE_URL = import.meta.env.VITE_API_URL ?? "";
let token: string | null = null;
let onUnauthorized: () => void = () => {};

export function setToken(value: string | null) {
  token = value;
}

export function setUnauthorizedHandler(handler: () => void) {
  onUnauthorized = handler;
}

export const api = createClient<paths>({ baseUrl: BASE_URL });

api.use({
  onRequest({ request }) {
    if (token) request.headers.set("Authorization", `Bearer ${token}`);
    return request;
  },
  onResponse({ response }) {
    // Token kedaluwarsa atau pemilik dinonaktifkan: paksa login ulang.
    if (response.status === 401 && token) onUnauthorized();
    return response;
  },
});

/** Ambil pesan yang layak ditampilkan dari tubuh error API (detail string atau daftar validasi). */
export function errorMessage(error: unknown, fallback = "Terjadi kesalahan. Coba lagi."): string {
  if (error && typeof error === "object" && "detail" in error) {
    const detail = (error as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((d) => (d && typeof d === "object" && "msg" in d ? String((d as { msg: unknown }).msg) : ""))
        .filter(Boolean)
        .join("; ") || fallback;
    }
  }
  return fallback;
}

/** Unduh berkas yang butuh header Authorization (tautan biasa tidak bisa). */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const res = await fetch(BASE_URL + path, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
  if (res.status === 401 && token) onUnauthorized();
  if (!res.ok) throw new Error("Unduhan gagal (HTTP " + res.status + ")");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Alamat dasar API (kosong = origin yang sama). Dipakai untuk permintaan yang bukan dari pengguna login. */
export const apiBase = (): string => BASE_URL;
