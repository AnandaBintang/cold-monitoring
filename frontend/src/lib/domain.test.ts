import { describe, expect, it } from "vitest";
import type { Measurement } from "./domain";
import { countEpisodes, episodes, isLate, statusOf } from "./domain";

const NOW = Date.parse("2026-12-14T08:35:00Z");
const ago = (min: number) => new Date(NOW - min * 60_000).toISOString();
const last = (minAgo: number, label: string | null) => ({ received_at: ago(minAgo), detection: { label } });

describe("statusOf", () => {
  it("memberi nama tampilan; hasil model tetap hanya Normal atau Anomali", () => {
    expect(statusOf({ status: "AKTIF" }, last(2, "Normal"), NOW).t).toBe("Aman");
    expect(statusOf({ status: "AKTIF" }, last(2, "Anomali"), NOW).t).toBe("Perlu dicek");
  });
  it("belum dianalisis bukan aman, data lama bukan aman, belum ada data bukan aman", () => {
    expect(statusOf({ status: "AKTIF" }, last(2, null), NOW).k).toBe("wait");
    expect(statusOf({ status: "AKTIF" }, last(60, "Normal"), NOW).k).toBe("quiet");   // diam lebih dari 20 menit
    expect(statusOf({ status: "AKTIF" }, null, NOW).k).toBe("none");
  });
  it("pengiriman selesai selalu 'Sudah sampai'", () => {
    expect(statusOf({ status: "SELESAI" }, last(2, "Anomali"), NOW).k).toBe("done");
  });
  it("data lama dengan label Anomali tetap Belum ada kabar, bukan diam-diam aman atau salah", () => {
    expect(statusOf({ status: "AKTIF" }, last(60, "Anomali"), NOW).k).toBe("quiet");
  });
});

function m(minAgo: number, temp: number, label: "Normal" | "Anomali" | null, delayMin = 0): Measurement {
  return { measurement_id: minAgo, event_id: "e" + minAgo, device_id: "D", measured_at: ago(minAgo), received_at: ago(minAgo - delayMin),
    delay_seconds: delayMin * 60, time_flag: "NORMAL", temperature: temp, humidity: null, vibration: null, light_lux: null,
    latitude: null, longitude: null, detection: { label, model_version: "v", analyzed_at: null } } as Measurement;
}

describe("episodes", () => {
  const data = [m(60, 5, "Normal"), m(50, 9.2, "Anomali"), m(45, 10.1, "Anomali", 40), m(40, 5, "Normal"), m(20, 0.5, "Anomali")];
  it("mengelompokkan Anomali berurutan dan menulis kalimat dari batas pengiriman", () => {
    const e = episodes(data, 2, 8);
    expect(e).toHaveLength(2);
    expect(e[1].items).toHaveLength(2);                         // terlama di akhir (urut terbaru dulu)
    expect(e[1].text).toContain("melewati batas atas 8 °C");
    expect(e[0].text).toContain("di bawah batas bawah 2 °C");
    expect(e[1].delayMs).toBe(40 * 60_000);
  });
  it("bila suhu masih dalam batas, jujur bahwa model menandai karena pola", () => {
    const e = episodes([m(10, 6, "Anomali")], 2, 8);
    expect(e[0].text).toContain("meski masih di dalam batas");
  });
  it("tidak ada kejadian bila tidak ada Anomali", () => {
    expect(episodes([m(10, 5, "Normal"), m(5, 5, null)], 2, 8)).toEqual([]);
  });
});

describe("countEpisodes dan isLate", () => {
  it("mengelompokkan waktu anomali yang berdekatan", () => {
    const t = (min: number) => NOW - min * 60_000;
    expect(countEpisodes([t(100), t(95), t(90), t(20), t(15)])).toBe(2);
    expect(countEpisodes([])).toBe(0);
  });
  it("tertahan bila diterima lebih dari 15 menit setelah diukur", () => {
    expect(isLate({ delay_seconds: 14 * 60 })).toBe(false);
    expect(isLate({ delay_seconds: 16 * 60 })).toBe(true);
  });
});
