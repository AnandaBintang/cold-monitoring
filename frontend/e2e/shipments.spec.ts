import { expect, test } from "@playwright/test";
import { ADMIN, MANAJER } from "./env";
import { login } from "./helpers";

test("Administrator mendaftarkan perangkat, membuat pengiriman, memasang perangkat, lalu menutupnya", async ({ page }) => {
  await login(page, ADMIN.username, ADMIN.password);

  // Perangkat: kredensial hanya tampil sekali.
  await page.getByRole("link", { name: "Administrasi" }).click();
  await page.getByRole("tab", { name: "Perangkat" }).click();
  await page.getByLabel("Device ID").fill("E2E-DEV-1");
  await page.getByRole("button", { name: "Daftarkan" }).click();
  await expect(page.getByText("Kredensial perangkat E2E-DEV-1 hanya ditampilkan sekali.")).toBeVisible();
  await page.getByRole("button", { name: "Sudah saya simpan" }).click();
  await expect(page.getByText("hanya ditampilkan sekali")).toHaveCount(0);
  await expect(page.getByRole("cell", { name: "E2E-DEV-1" })).toBeVisible();

  // Pengiriman baru.
  await page.getByRole("link", { name: "Pengiriman" }).click();
  await page.getByLabel("Komoditas").fill("Tuna");
  await page.getByLabel("Asal").fill("Surabaya");
  await page.getByLabel("Tujuan").fill("Malang");
  await page.getByRole("button", { name: "Buat", exact: true }).click();
  const made = page.getByRole("status").filter({ hasText: /Pengiriman .+ dibuat\./ });
  await expect(made).toBeVisible();
  const id = (await made.innerText()).match(/Pengiriman (\S+) dibuat/)![1];

  // Pasang perangkat pada baris pengiriman itu.
  const row = page.getByRole("row").filter({ has: page.getByRole("link", { name: id, exact: true }) });
  await row.getByRole("button", { name: "Pasang perangkat" }).click();
  await row.getByLabel("Device ID").fill("E2E-DEV-1");
  await row.getByRole("button", { name: "Pasang", exact: true }).click();
  await expect(page.getByRole("status").filter({ hasText: `Perangkat E2E-DEV-1 dipasang pada ${id}.` })).toBeVisible();

  // Tutup: dialog konfirmasi harus muncul, dan menolaknya tidak menutup apa pun.
  const dialogs: string[] = [];
  page.once("dialog", (d) => { dialogs.push(d.message()); void d.dismiss(); });
  await row.getByRole("button", { name: "Tutup" }).click();
  await expect.poll(() => dialogs.length).toBe(1);
  expect(dialogs[0]).toContain(`Tutup pengiriman ${id}?`);
  await expect(row.getByRole("cell", { name: "Aktif" })).toBeVisible();

  page.once("dialog", (d) => void d.accept());
  await row.getByRole("button", { name: "Tutup" }).click();
  await expect(page.getByRole("status").filter({ hasText: `Pengiriman ${id} ditutup.` })).toBeVisible();
  await expect(row.getByRole("cell", { name: "Selesai" })).toBeVisible();
  await expect(row.getByRole("button", { name: "Tutup" })).toHaveCount(0);
});

test("Manajer melihat pengiriman tetapi tanpa formulir pembuatan", async ({ page }) => {
  await login(page, MANAJER.username, MANAJER.password);
  await page.getByRole("link", { name: "Pengiriman" }).click();
  await expect(page.getByRole("heading", { name: "Daftar", exact: false })).toBeVisible();
  await expect(page.getByText("Buat pengiriman")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Tutup" })).toHaveCount(0);
});
