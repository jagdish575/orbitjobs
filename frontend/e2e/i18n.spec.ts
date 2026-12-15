import { expect, test } from "@playwright/test";

test("switching to Arabic renders right-to-left and persists after reload", async ({ page }) => {
  await page.goto("/en/jobs");
  await page.getByLabel("Change language").selectOption("ar");
  await expect(page).toHaveURL(/\/ar\/jobs/);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
  await expect(page.locator("html")).toHaveAttribute("lang", "ar");

  await page.goto("/");
  await expect(page).toHaveURL(/\/ar\/?$/);
  await expect(page.locator("html")).toHaveAttribute("dir", "rtl");
});

test("job descriptions are labelled as untranslated in other languages", async ({ page }) => {
  await page.goto("/de/jobs/fixture-python-developer");
  await expect(page.getByText("Nicht übersetzt.", { exact: false })).toBeVisible();
});
