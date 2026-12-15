import { expect, test } from "@playwright/test";

for (const path of ["/en", "/en/jobs", "/en/jobs/fixture-python-developer", "/en/companies", "/ar"]) {
  test(`no horizontal overflow on ${path}`, async ({ page }) => {
    await page.goto(path);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
  });
}

test("homepage shows real stats from the database", async ({ page }) => {
  await page.goto("/en");
  const stats = page.getByRole("region", { name: "JobOrbit AI today" });
  await expect(stats.getByText("Open roles")).toBeVisible();
  await expect(stats.locator("dd").first()).toHaveText("8");
});
