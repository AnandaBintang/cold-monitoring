import { expect, type Page } from "@playwright/test";

/** Panduan pengantar otomatis ditandai selesai supaya tidak menutupi halaman; tes panduan menghapus tandanya sendiri. */
export async function skipTour(page: Page) {
  await page.addInitScript(() => window.localStorage.setItem("scc-tour-v3", "done"));
}

export async function login(page: Page, username: string, password: string) {
  await skipTour(page);
  await page.goto("/login");
  await page.getByLabel("Username").fill(username);
  await page.getByLabel("Kata sandi").fill(password);
  await page.getByRole("button", { name: "Masuk" }).click();
  await expect(page.getByRole("navigation", { name: "Navigasi utama" })).toBeVisible();
}
