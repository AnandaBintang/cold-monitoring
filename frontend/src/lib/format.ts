// Format tampilan. Semua waktu ditampilkan dalam WIB (Asia/Jakarta), sama dengan laporan CSV (A-18),
// supaya angka yang dibaca di layar dan di berkas unduhan sama. Penyimpanan dan API tetap UTC.
const BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
export const TZ = "Asia/Jakarta";
export const MIN = 60_000;
export const HOUR = 3_600_000;
/** Lebih lama dari ini antara diukur dan diterima, data disebut "tertahan" (perangkat sempat tanpa sinyal). */
export const LATE_MS = 15 * MIN;
/** Pengiriman aktif tanpa data baru selama ini disebut "Belum ada kabar". */
export const QUIET_MS = 20 * MIN;

const parts = new Intl.DateTimeFormat("en-GB", {
  timeZone: TZ, year: "numeric", month: "numeric", day: "numeric",
  hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});

function wib(ms: number) {
  const p = Object.fromEntries(parts.formatToParts(new Date(ms)).map((x) => [x.type, x.value]));
  return { y: +p.year, mo: +p.month, d: +p.day, h: p.hour, mi: p.minute };
}

export const toMs = (iso: string | null | undefined): number => (iso ? Date.parse(iso) : NaN);

/** 15.35 */
export function jam(ms: number): string {
  const t = wib(ms);
  return `${t.h}.${t.mi}`;
}
/** 14 Des */
export function tgl(ms: number): string {
  const t = wib(ms);
  return `${t.d} ${BULAN[t.mo - 1]}`;
}
export const sameDay = (a: number, b: number): boolean => tgl(a) === tgl(b) && wib(a).y === wib(b).y;
/** Jam bila hari ini, bila tidak "14 Des, 15.35". */
export function when(ms: number, now = Date.now()): string {
  return sameDay(ms, now) ? jam(ms) : `${tgl(ms)}, ${jam(ms)}`;
}
export const tglJam = (ms: number): string => `${tgl(ms)} ${jam(ms)}`;

/** 5_400_000 ms -> "1 jam 30 menit"; di bawah semenit -> "kurang dari 1 menit". */
export function lama(ms: number): string {
  const m = Math.round(ms / MIN);
  if (m < 1) return "kurang dari 1 menit";
  const h = Math.floor(m / 60);
  return h ? (m % 60 ? `${h} jam ${m % 60} menit` : `${h} jam`) : `${m} menit`;
}
/** Seperti `lama` tetapi untuk detik, dan menulis hari untuk selisih besar. */
export function formatDelay(seconds: number): string {
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return "kurang dari 1 menit";
  const days = Math.floor(s / 86400);
  const hours = Math.floor((s % 86400) / 3600);
  const minutes = Math.floor((s % 3600) / 60);
  const out: string[] = [];
  if (days) out.push(`${days} hari`);
  if (hours) out.push(`${hours} jam`);
  if (minutes && !days) out.push(`${minutes} menit`);
  return out.join(" ");
}

/** 3.5 -> "3,5"; tanda minus memakai karakter minus sungguhan. */
export function n1(v: number | null | undefined): string {
  return v == null ? "–" : v.toFixed(1).replace(".", ",").replace("-", "−");
}
export function nn(v: number | null | undefined): string {
  return v == null ? "–" : Number.isInteger(v) ? String(v).replace("-", "−") : n1(v);
}
export const deg = (v: number | null | undefined): string => (v == null ? "–" : `${n1(v)} °C`);

/** Awal hari ini menurut WIB, sebagai ISO UTC (untuk parameter `from`). */
export function startOfTodayIso(now = Date.now()): string {
  const t = wib(now);
  return new Date(Date.UTC(t.y, t.mo - 1, t.d) - 7 * HOUR).toISOString();
}

/** Nilai input datetime-local menjadi ISO UTC. */
export function localInputToIso(value: string): string | undefined {
  if (!value) return undefined;
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? undefined : d.toISOString();
}
