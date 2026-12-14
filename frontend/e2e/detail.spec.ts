import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { MANAJER, OPERATOR } from "./env";
import { login } from "./helpers";

const shipment = () => process.env.E2E_SHIPMENT as string;

test("dashboard menampilkan pengiriman demo dengan jumlah anomali", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  const card = page.locator(".card").filter({ has: page.getByRole("link", { name: shipment(), exact: true }) });
  await expect(card.getByText("Anomali tercatat:")).toBeVisible();
});

test("detail pengiriman: grafik, peta, tabel dengan dua label waktu, status berupa teks", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await page.goto(`/shipments/${shipment()}`);
  await expect(page.getByRole("heading", { name: shipment() })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Grafik suhu" })).toBeVisible();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  // Data demo tidak membawa GPS (opsional, A-25), jadi peta menampilkan keterangan kosong, bukan peta.
  await expect(page.getByText("Belum ada data lokasi dari perangkat")).toBeVisible();
  const table = page.getByRole("table").last();
  await expect(table.getByRole("columnheader", { name: /Diukur pada/ })).toBeVisible();
  await expect(table.getByRole("columnheader", { name: /Diterima server pada/ })).toBeVisible();
  // Status tidak hanya warna: teks Normal dan Anomali sama-sama ada (skenario demo menyuntikkan lonjakan suhu).
  await expect(table.getByText("Normal").first()).toBeVisible();
  await expect(table.getByText("Anomali").first()).toBeVisible();
});

test("log anomali hanya memuat baris Anomali", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await page.goto(`/shipments/${shipment()}/anomalies`);
  const rows = page.getByRole("table").getByRole("row");
  await expect(rows.nth(1)).toBeVisible();
  await expect(page.getByRole("table").getByText("Normal", { exact: true })).toHaveCount(0);
});

test("unduh CSV: berkas terbaca orang awam (BOM, judul Indonesia, waktu WIB, status teks)", async ({ page }) => {
  await login(page, MANAJER.username, MANAJER.password);
  await page.goto(`/shipments/${shipment()}`);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Unduh laporan CSV" }).click(),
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
