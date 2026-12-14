import { describe, expect, it } from "vitest";
import { deg, formatDelay, jam, lama, localInputToIso, n1, nn, sameDay, startOfTodayIso, tgl, when } from "./format";

// 2026-12-14 08:35 UTC = 15.35 WIB
const T = Date.parse("2026-12-14T08:35:00Z");

describe("waktu WIB", () => {
  it("menampilkan jam dan tanggal dalam WIB, bukan zona peramban", () => {
    expect(jam(T)).toBe("15.35");
    expect(tgl(T)).toBe("14 Des");
    expect(jam(Date.parse("2026-12-14T17:05:00Z"))).toBe("00.05");       // lewat tengah malam WIB
    expect(tgl(Date.parse("2026-12-14T17:05:00Z"))).toBe("15 Des");
  });
  it("when: jam saja bila hari ini, bila tidak dengan tanggal", () => {
    expect(when(T, T + 3600_000)).toBe("15.35");
    expect(when(T, T + 2 * 86400_000)).toBe("14 Des, 15.35");
    expect(sameDay(T, T + 60_000)).toBe(true);
  });
  it("awal hari ini menurut WIB, bukan UTC", () => {
    expect(startOfTodayIso(T)).toBe("2026-12-13T17:00:00.000Z");
    expect(startOfTodayIso(Date.parse("2026-12-14T18:00:00Z"))).toBe("2026-12-14T17:00:00.000Z");
  });
});

describe("lama dan formatDelay", () => {
  it("menulis jam dan menit", () => {
    expect(lama(5400_000)).toBe("1 jam 30 menit");
    expect(lama(6 * 3600_000)).toBe("6 jam");
    expect(lama(20_000)).toBe("kurang dari 1 menit");
    expect(formatDelay(5410)).toBe("1 jam 30 menit");
    expect(formatDelay(2 * 86400 + 3600)).toBe("2 hari 1 jam");
    expect(formatDelay(-5)).toBe("kurang dari 1 menit");
  });
});

describe("angka", () => {
  it("memakai koma desimal dan tanda minus sungguhan, dan menangani kosong", () => {
    expect(n1(3.25)).toBe("3,3");
    expect(n1(-18)).toBe("−18,0");
    expect(nn(8)).toBe("8");
    expect(nn(-25)).toBe("−25");
    expect(nn(2.5)).toBe("2,5");
    expect(deg(null)).toBe("–");
    expect(deg(5)).toBe("5,0 °C");
  });
  it("localInputToIso menolak nilai kosong atau rusak", () => {
    expect(localInputToIso("")).toBeUndefined();
    expect(localInputToIso("bukan tanggal")).toBeUndefined();
    expect(localInputToIso("2026-12-06T10:00")).toMatch(/Z$/);
  });
});
