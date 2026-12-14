import type { Schemas } from "../api/client";
import { deg, LATE_MS, nn, QUIET_MS, toMs } from "./format";

export type Measurement = Schemas["MeasurementOut"];
export type Card = Schemas["ShipmentCard"];

export type Kind = "done" | "none" | "quiet" | "wait" | "alert" | "safe";
export interface Status { k: Kind; t: string; g: string }

/**
 * Status tampilan sebuah pengiriman. Hasil model tetap hanya Normal atau Anomali (A-12); kata
 * "Aman" dan "Perlu dicek" adalah penamaan tampilan untuk keduanya (A-28). "Belum ada kabar",
 * "Sedang diperiksa" dan "Belum ada data" bukan keluaran model: itu keadaan data (belum ada, sudah lama
 * tidak masuk, atau belum dianalisis), dan tidak pernah dianggap aman.
 */
export function statusOf(s: { status: string }, last: { received_at: string; detection: { label?: string | null } } | null | undefined,
                         now = Date.now()): Status {
  if (s.status !== "AKTIF") return { k: "done", t: "Sudah sampai", g: "✓" };
  if (!last) return { k: "none", t: "Belum ada data", g: "–" };
  if (now - toMs(last.received_at) > QUIET_MS) return { k: "quiet", t: "Belum ada kabar", g: "?" };
  const l = last.detection.label;
  if (!l) return { k: "wait", t: "Sedang diperiksa", g: "…" };
  return l === "Anomali" ? { k: "alert", t: "Perlu dicek", g: "!" } : { k: "safe", t: "Aman", g: "✓" };
}

export const isLate = (m: { delay_seconds: number }): boolean => m.delay_seconds * 1000 > LATE_MS;

export interface Episode { start: number; end: number; items: Measurement[]; text: string; delayMs: number; arrived: number }

/**
 * Kejadian = rentetan pengukuran Anomali yang berurutan (tanpa pengukuran Normal di antaranya).
 * Kalimatnya dibuat dari suhu dan batas pengiriman; bila suhu masih dalam batas, dikatakan terus terang
 * bahwa model menandainya karena pola, bukan karena batas.
 */
export function episodes(ms: Measurement[], tmin: number | null, tmax: number | null): Episode[] {
  const out: Episode[] = [];
  let cur: Episode | null = null;
  for (const m of ms) {
    if (m.detection.label === "Anomali") {
      const t = toMs(m.measured_at);
      if (!cur) { cur = { start: t, end: t, items: [], text: "", delayMs: 0, arrived: 0 }; out.push(cur); }
      cur.end = t;
      cur.items.push(m);
    } else cur = null;
  }
  for (const e of out) {
    const hi = e.items.reduce((a, m) => (m.temperature > a.temperature ? m : a));
    const lo = e.items.reduce((a, m) => (m.temperature < a.temperature ? m : a));
    if (tmax != null && hi.temperature > tmax) e.text = `Suhu naik sampai <b>${deg(hi.temperature)}</b>, melewati batas atas ${nn(tmax)} °C.`;
    else if (tmin != null && lo.temperature < tmin) e.text = `Suhu turun sampai <b>${deg(lo.temperature)}</b>, di bawah batas bawah ${nn(tmin)} °C.`;
    else e.text = `Suhu menyimpang dari pola yang biasa (<b>${deg(hi.temperature)}</b>), meski masih di dalam batas. Biasanya terjadi saat pintu dibuka atau pendingin bermasalah.`;
    e.delayMs = Math.max(...e.items.map((m) => m.delay_seconds * 1000));
    e.arrived = Math.max(...e.items.map((m) => toMs(m.received_at)));
  }
  return out.reverse();
}

/** Kejadian dari daftar anomali saja (tanpa pengukuran Normal di antaranya): dikelompokkan bila berjarak <= 30 menit. */
export function countEpisodes(anomalyTimes: number[], gapMs = 30 * 60_000): number {
  const ts = [...anomalyTimes].sort((a, b) => a - b);
  return ts.reduce((n, t, i) => (i === 0 || t - ts[i - 1] > gapMs ? n + 1 : n), 0);
}

export const num = (v: string): number | null => (v.trim() === "" ? null : Number(v));
