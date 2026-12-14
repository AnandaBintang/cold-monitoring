import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { MANAJER, OPERATOR } from "./env";
import { login } from "./helpers";

const shipment = () => process.env.E2E_SHIPMENT as string;

test("daftar pengiriman: banner, kartu dengan suhu, status teks, dan dua jam berbeda", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await expect(page.getByRole("heading", { name: "Pengiriman", exact: true })).toBeVisible();
  const card = page.getByRole("link", { name: new RegExp(`Buka pengiriman ${shipment()}`) });
  await expect(card).toBeVisible();
  await expect(card.locator(".chip")).toHaveText(/Aman|Perlu dicek|Belum ada kabar|Sedang diperiksa/);
  await expect(card.getByText(/Diukur pukul/)).toContainText("masuk sistem pukul");
  await expect(page.locator(".banner")).toContainText(/dalam batas aman|perlu dicek sekarang/);
});

test("detail pengiriman: grafik dengan segitiga anomali, kejadian, dua label waktu", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await page.goto(`/shipments/${shipment()}`);
  await expect(page.getByRole("heading", { name: "Suhu selama perjalanan" })).toBeVisible();
  await expect(page.getByRole("img", { name: /Grafik suhu/ })).toBeVisible();
  // Skenario demo menyuntikkan lonjakan suhu: ada titik Anomali (segitiga) dan kejadian bertulis.
  await expect(page.locator("polygon.c-bad").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kejadian" })).toBeVisible();
  await expect(page.locator(".ev").first()).toContainText("Data ini baru masuk");
  // Rentang waktu bisa diganti.
  await page.getByRole("button", { name: "6 jam" }).click();
  await expect(page.getByRole("button", { name: "6 jam" })).toHaveAttribute("aria-pressed", "true");
  // Tabel: dua label waktu, status berupa teks.
  await page.getByText(/Semua catatan suhu/).click();
  const table = page.getByRole("table");
  await expect(table.getByRole("columnheader", { name: "Diukur" })).toBeVisible();
  await expect(table.getByRole("columnheader", { name: "Masuk sistem" })).toBeVisible();
  await page.getByRole("button", { name: "Semua", exact: true }).click();
  await expect(table.getByText("Di luar batas").first()).toBeVisible();
  await expect(table.getByText("Aman").first()).toBeVisible();
  // Tooltip grafik berisi dua jam.
  const svg = page.getByRole("img", { name: /Grafik suhu/ });
  const box = (await svg.boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.5);
  await expect(page.locator(".tip")).toContainText("Masuk sistem pukul");
});

test("laporan: ringkasan, kejadian, riwayat kiriman alat, dan unduh CSV yang terbaca orang awam", async ({ page }) => {
  await login(page, MANAJER.username, MANAJER.password);
  await page.getByRole("link", { name: "Laporan" }).click();
  await page.getByRole("button", { name: new RegExp(shipment()) }).click();
  await expect(page.getByText(/catatan suhu dari/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Kejadian selama perjalanan" })).toBeVisible();
  await page.getByText(/Riwayat pengiriman data dari alat/).click();
  await expect(page.getByRole("columnheader", { name: "Dobel" })).toBeVisible();

  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Unduh laporan (CSV)" }).click(),
  ]);
  expect(download.suggestedFilename()).toBe(`${shipment()}.csv`);
  const text = await readFile((await download.path())!, "utf8");
  expect(text.charCodeAt(0)).toBe(0xfeff);
  const [header, first] = text.slice(1).split("\r\n");
  expect(header).toContain("Diukur pada (WIB)");
  expect(header).toContain("Diterima server pada (WIB)");
  expect(first).toMatch(/\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}/);
  expect(text).toMatch(/,(Normal|Anomali),/);
  expect(text).not.toMatch(/pengemudi/i);
});

test("nomor pengiriman yang salah di Laporan dijawab dengan pesan, bukan halaman kosong", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await page.goto("/report?id=SHP-0-0");
  await expect(page.getByText("tidak ditemukan")).toBeVisible();
});
