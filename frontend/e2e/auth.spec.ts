import { expect, test } from "@playwright/test";
import { ADMIN, MANAJER, OPERATOR } from "./env";
import { login, skipTour } from "./helpers";

test("sandi salah menampilkan pesan umum dan tetap di halaman masuk", async ({ page }) => {
  await skipTour(page);
  await page.goto("/login");
  await page.getByLabel("Username").fill(ADMIN.username);
  await page.getByLabel("Kata sandi").fill("salah-sekali");
  await page.getByRole("button", { name: "Masuk" }).click();
  await expect(page.getByRole("alert")).toHaveText("Username atau kata sandi salah.");
  await expect(page).toHaveURL(/\/login$/);
});

test("halaman terlindung mengarahkan ke login lalu kembali setelah masuk", async ({ page }) => {
  await skipTour(page);
  await page.goto("/ice-calculator");
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel("Username").fill(OPERATOR.username);
  await page.getByLabel("Kata sandi").fill(OPERATOR.password);
  await page.getByRole("button", { name: "Masuk" }).click();
  await expect(page.getByRole("heading", { name: "Kalkulator Kebutuhan Es" })).toBeVisible();
});

test("keluar mengembalikan ke halaman masuk dan token tidak tersisa", async ({ page }) => {
  await login(page, ADMIN.username, ADMIN.password);
  await page.getByRole("button", { name: "Keluar" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
});

test("Manajer tidak melihat menu Pengaturan dan ditolak di URL langsung", async ({ page }) => {
  await login(page, MANAJER.username, MANAJER.password);
  await expect(page.getByRole("link", { name: "Pengaturan" })).toHaveCount(0);
  await page.goto("/settings");
  await expect(page.getByRole("alert")).toHaveText("Peran Anda tidak berhak membuka halaman ini.");
});
