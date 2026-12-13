import { describe, expect, it } from "vitest";
import { formatDelay, formatTemp, isDelayed, localInputToIso, statusOf } from "./format";

describe("formatDelay", () => {
  it("menulis jam dan menit", () => {
    expect(formatDelay(5410)).toBe("1 jam 30 menit");
    expect(formatDelay(6 * 3600)).toBe("6 jam");
    expect(formatDelay(125)).toBe("2 menit");
  });
  it("menangani nilai kecil dan hari", () => {
    expect(formatDelay(3)).toBe("kurang dari 1 menit");
    expect(formatDelay(-5)).toBe("kurang dari 1 menit");
    expect(formatDelay(2 * 86400 + 3600)).toBe("2 hari 1 jam");
  });
});

describe("isDelayed", () => {
  it("menandai data lebih dari 5 menit sebagai tertunda", () => {
    expect(isDelayed(299)).toBe(false);
    expect(isDelayed(301)).toBe(true);
  });
});

describe("statusOf", () => {
  it("memberi teks untuk setiap keadaan, termasuk belum dianalisis", () => {
    expect(statusOf({ label: "Anomali" })).toEqual({ kind: "anomaly", text: "Anomali" });
    expect(statusOf({ label: "Normal" })).toEqual({ kind: "normal", text: "Normal" });
    expect(statusOf({ label: null })).toEqual({ kind: "pending", text: "Belum dianalisis" });
    expect(statusOf(undefined).text).toBe("Belum dianalisis");   // tidak pernah dianggap Normal
  });
});

describe("formatTemp dan localInputToIso", () => {
  it("memformat suhu dan menolak nilai kosong", () => {
    expect(formatTemp(3.2)).toBe("3.20 °C");
    expect(formatTemp(null)).toBe("-");
    expect(localInputToIso("")).toBeUndefined();
    expect(localInputToIso("bukan tanggal")).toBeUndefined();
    expect(localInputToIso("2026-12-06T10:00")).toMatch(/Z$/);
  });
});

describe("formatDateTime", () => {
  it("memformat waktu UTC dengan zona dan menolak nilai kosong atau rusak", async () => {
    const { formatDateTime } = await import("./format");
    expect(formatDateTime("2026-12-06T09:30:10Z")).toMatch(/2026/);
    expect(formatDateTime(null)).toBe("-");
    expect(formatDateTime("bukan waktu")).toBe("-");
  });
});
