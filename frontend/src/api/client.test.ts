import { describe, expect, it } from "vitest";
import { errorMessage } from "./client";

describe("errorMessage", () => {
  it("memakai detail string", () => {
    expect(errorMessage({ detail: "Username sudah dipakai." })).toBe("Username sudah dipakai.");
  });
  it("menggabungkan pesan validasi FastAPI", () => {
    expect(errorMessage({ detail: [{ msg: "Field required" }, { msg: "Input salah" }] })).toBe("Field required; Input salah");
  });
  it("memberi pesan bawaan untuk bentuk tak dikenal", () => {
    expect(errorMessage(undefined)).toMatch(/Terjadi kesalahan/);
    expect(errorMessage({ detail: [] }, "Gagal")).toBe("Gagal");
  });
});
