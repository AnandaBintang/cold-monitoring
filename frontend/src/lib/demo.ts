import { useSyncExternalStore } from "react";
import { api, apiBase, errorMessage } from "../api/client";
import { clamp } from "./chart";
import { MIN } from "./format";

/**
 * Mode demo: halaman berperan sebagai alat sensor di dalam truk dan mengirim data ke API SUNGGUHAN
 * lewat POST /measurements dengan kunci alat, persis seperti alat asli. Butuh akun Administrator
 * (untuk mendaftarkan alat) dan worker deteksi yang berjalan agar hasil Normal/Anomali muncul.
 * Waktu memakai jam sungguhan: server menolak waktu ukur di masa depan, jadi "tanpa sinyal" dibuat
 * dengan mengirim catatan yang diukur 5 sampai 40 menit lalu sekaligus, seperti alat yang baru
 * mendapat sinyal kembali. Kunci alat hanya ada di memori halaman ini dan hilang saat dimuat ulang.
 */
export interface FeedItem { id: number; t: number; text: string; warn?: boolean; tech?: unknown }
interface State {
  ready: boolean; busy: boolean; error: string | null;
  shipmentId: string | null; deviceId: string | null;
  broken: boolean; spike: boolean; temp: number; sent: number; feed: FeedItem[];
}

const MID = 5;
const initial = (): State => ({ ready: false, busy: false, error: null, shipmentId: null, deviceId: null,
  broken: false, spike: false, temp: MID, sent: 0, feed: [] });

let state = initial();
let key: string | null = null;
let counter = 0, feedSeq = 0;
let lastBatch: unknown[] | null = null;
const subs = new Set<() => void>();
const emit = (p: Partial<State>) => { state = { ...state, ...p }; subs.forEach((f) => f()); };
export const useDemo = (): State => useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => state);
export const demoState = (): State => state;

const noise = () => (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
const say = (text: string, extra: Partial<FeedItem> = {}) =>
  emit({ feed: [{ id: ++feedSeq, t: Date.now(), text, ...extra }, ...state.feed].slice(0, 30) });

function nextTemp(): number {
  let t = state.temp;
  t += state.broken ? 0.65 + noise() * 0.15 : (MID + 0.3 - t) * 0.3 + noise() * 0.3;
  if (state.spike) { t += 4.4; emit({ spike: false }); }
  return +clamp(t, -30, 40).toFixed(1);
}
const reading = (at: number) => {
  const temp = nextTemp();
  emit({ temp });
  return { event_id: `DEMO-${state.deviceId}-${++counter}`, measured_at: new Date(at).toISOString(), temperature: temp, humidity: +clamp(75 + noise() * 3, 30, 98).toFixed(1) };
};

interface Reply { status: number; body: { accepted?: string[]; duplicates?: string[]; rejected?: { event_id: string; reason: string }[]; detail?: unknown } | null }
async function send(items: unknown[], opts: { deviceId?: string; key?: string } = {}): Promise<Reply> {
  const res = await fetch(`${apiBase()}/api/v1/measurements`, {
    method: "POST", headers: { "Content-Type": "application/json", "X-Device-Key": opts.key ?? key ?? "" },
    body: JSON.stringify({ device_id: opts.deviceId ?? state.deviceId, shipment_id: state.shipmentId, measurements: items }),
  }).catch(() => null);
  if (!res) return { status: 0, body: null };
  return { status: res.status, body: await res.json().catch(() => null) };
}

function report(r: Reply, n: number, label: string) {
  if (r.status === 0) return say("Tidak bisa menghubungi server. Data tetap di alat dan akan dicoba lagi.", { warn: true });
  if (r.status === 503) return say("Server sedang gangguan. Alat tidak menghapus datanya dan akan mengirim ulang.", { warn: true, tech: r });
  if (r.status === 401) return say("Ditolak: alat tidak dikenal atau kuncinya salah. Tidak ada data yang tersimpan.", { warn: true, tech: r });
  if (r.status !== 200 || !r.body) return say(`Ditolak server (HTTP ${r.status}).`, { warn: true, tech: r });
  const a = r.body.accepted?.length ?? 0, d = r.body.duplicates?.length ?? 0, x = r.body.rejected?.length ?? 0;
  const parts = [`${a} tersimpan`];
  if (d) parts.push(`${d} dobel (dikenali dan tidak disimpan lagi)`);
  if (x) parts.push(`${x} rusak (ditolak)`);
  say(`${label}: ${n} catatan dikirim, ${parts.join(", ")}.`, { warn: x > 0, tech: r.body });
}

async function guard(fn: () => Promise<void>) {
  if (state.busy) return;
  emit({ busy: true, error: null });
  try { await fn(); } catch (e) { emit({ error: e instanceof Error ? e.message : "Terjadi kesalahan." }); }
  emit({ busy: false });
}

export const demo = {
  setup: () => guard(async () => {
    const suffix = Math.random().toString(36).slice(2, 6).toUpperCase();
    const dev = unwrapData(await api.POST("/api/v1/devices", { body: { device_id: `DEMO-${suffix}`, description: "Alat contoh (Mode demo)" } }));
    const ship = unwrapData(await api.POST("/api/v1/shipments", { body: { commodity_type: "Vaksin (demo)", temp_min_c: 2, temp_max_c: 8, origin: "Surabaya", destination: "Makassar" } }));
    unwrapData(await api.POST("/api/v1/shipments/{shipment_id}/devices", { params: { path: { shipment_id: ship.shipment_id } },
      body: { device_id: dev.device_id, attached_at: new Date(Date.now() - 3 * 3600_000).toISOString() } }));
    key = dev.credential; counter = 0; lastBatch = null;
    emit({ ready: true, shipmentId: ship.shipment_id, deviceId: dev.device_id, broken: false, spike: false, temp: MID, sent: 0, feed: [] });
    say(`Pengiriman contoh ${ship.shipment_id} dibuat dan alat ${dev.device_id} dipasang. Suhu aman: 2 sampai 8 °C.`);
  }),
  now: () => guard(async () => {
    const items = [reading(Date.now() - 5000)];
    lastBatch = items;
    const r = await send(items); report(r, 1, "Catatan baru");
    if (r.status === 200) emit({ sent: state.sent + 1 });
  }),
  offline: () => guard(async () => {
    const t0 = Date.now();
    const items = Array.from({ length: 8 }, (_, i) => reading(t0 - (8 - i) * 5 * MIN));
    lastBatch = items;
    say("Alat tanpa sinyal selama 40 menit. Selama itu alat tetap mencatat dan menyimpannya di dalam.");
    const r = await send(items); report(r, 8, "Sinyal kembali, semua catatan yang tertahan dikirim sekaligus");
    if (r.status === 200) emit({ sent: state.sent + 8 });
  }),
  toggleCooling: () => { emit({ broken: !state.broken }); say(state.broken ? "Pendingin dirusak. Suhu akan naik pelan-pelan." : "Pendingin diperbaiki. Suhu kembali turun.", { warn: state.broken }); },
  door: () => { emit({ spike: true }); say("Pintu dibuka. Suhu akan melonjak pada catatan berikutnya.", { warn: true }); },
  resend: () => guard(async () => {
    if (!lastBatch) return say("Belum ada kiriman untuk diulang.", { warn: true });
    report(await send(lastBatch), lastBatch.length, "Kiriman yang sama dikirim lagi");
  }),
  broken: () => guard(async () => {
    const good = reading(Date.now() - 60_000);
    const items = [good, { event_id: `DEMO-X-${++counter}`, measured_at: new Date().toISOString().slice(0, 19), temperature: 3 },   // tanpa zona waktu
      { event_id: `DEMO-Y-${++counter}`, measured_at: new Date(Date.now() - 120_000).toISOString(), temperature: "dingin" }];
    report(await send(items), 3, "Kiriman dengan data rusak");
  }),
  fake: () => guard(async () => {
    report(await send([reading(Date.now() - 60_000)], { deviceId: "ALAT-PALSU", key: "kunci-palsu" }), 1, "Alat palsu");
  }),
};

function unwrapData<T>(r: { data?: T; error?: unknown }): T {
  if (r.data === undefined) throw new Error(errorMessage(r.error));
  return r.data;
}
