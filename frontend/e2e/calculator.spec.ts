import { expect, test } from "@playwright/test";
import { OPERATOR } from "./env";
import { login } from "./helpers";

// Kasus acuan dari Teknik Logistik (A-24): Tuna 30 kg dan Cumi 20 kg, 28 °C, 1,5 jam, luar 30 °C.
test("kalkulator es menghitung kasus acuan dan memberi status berupa teks", async ({ page }) => {
  await login(page, OPERATOR.username, OPERATOR.password);
  await page.getByRole("link", { name: "Kalkulator Es" }).click();
  await page.getByLabel("Berat produk 1 (kg)").fill("30");
  await page.getByRole("button", { name: "Tambah produk" }).click();
  await page.getByLabel("Jenis produk 2").selectOption("Cumi");
  await page.getByLabel("Berat produk 2 (kg)").fill("20");
  await page.getByLabel("Suhu awal produk (°C)").fill("28");
  await page.getByLabel("Durasi perjalanan (jam)").fill("1.5");
  await page.getByLabel("Suhu luar (°C)").fill("30");
  await page.getByRole("button", { name: "Hitung" }).click();
  await expect(page.getByRole("status")).toContainText("Status: AMAN");
  await expect(page.getByText("15,49 kg").first()).toBeVisible();
});
