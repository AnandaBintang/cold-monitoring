import type { Schemas } from "../api/client";

export type Detection = Schemas["DetectionOut"];

// dateStyle/timeStyle tidak boleh digabung dengan timeZoneName, jadi komponen ditulis eksplisit.
const dateTime = new Intl.DateTimeFormat("id-ID", {
  day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", second: "2-digit",
  timeZoneName: "short",
});

/** Waktu dari API (UTC) ditampilkan dalam zona waktu peramban dengan singkatan zonanya. */
export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "-";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "-" : dateTime.format(d);
}

/** Jam singkat untuk sumbu grafik. */
export function formatShortTime(iso: string): string {
  return new Date(iso).toLocaleString("id-ID", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

/** 5410 -> "1 jam 30 menit"; di bawah semenit -> "kurang dari 1 menit". */
export function formatDelay(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return "kurang dari 1 menit";
  const days = Math.floor(s / 86400);
  const hours = Math.floor((s % 86400) / 3600);
  const minutes = Math.floor((s % 3600) / 60);
  const parts: string[] = [];
  if (days) parts.push(`${days} hari`);
  if (hours) parts.push(`${hours} jam`);
  if (minutes && !days) parts.push(`${minutes} menit`);
  return parts.join(" ");
}

/** Lebih lama dari ini, data dianggap tertunda dan tidak boleh disajikan sebagai real-time. */
export const DELAYED_AFTER_SECONDS = 300;

export function isDelayed(seconds: number): boolean {
  return seconds > DELAYED_AFTER_SECONDS;
}

export type StatusKind = "normal" | "anomaly" | "pending";

export function statusOf(detection: Detection | null | undefined): { kind: StatusKind; text: string } {
  if (detection?.label === "Anomali") return { kind: "anomaly", text: "Anomali" };
  if (detection?.label === "Normal") return { kind: "normal", text: "Normal" };
  return { kind: "pending", text: "Belum dianalisis" };
}

export function formatTemp(value: number | null | undefined): string {
  return value == null ? "-" : `${value.toFixed(2)} °C`;
}

/** Nilai input datetime-local (zona waktu peramban) menjadi ISO UTC untuk parameter API. */
export function localInputToIso(value: string): string | undefined {
  if (!value) return undefined;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? undefined : d.toISOString();
}
