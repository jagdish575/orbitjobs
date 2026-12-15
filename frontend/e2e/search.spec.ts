import { expect, test } from "@playwright/test";

test("search finds a job and Apply goes to the original application URL", async ({ page, request }) => {
  await page.goto("/en");
  await page.getByPlaceholder("Role, skill or company").fill("python");
  await page.getByRole("button", { name: "Search jobs" }).click();
  await expect(page).toHaveURL(/\/en\/jobs\?q=python/);

  await page.getByRole("link", { name: "Senior Python Developer" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Senior Python Developer" })).toBeVisible();

  const apply = page.getByRole("link", { name: /Apply on example\.com/ });
  await expect(apply).toHaveAttribute("href", "/api/jobs/fixture-python-developer/apply");
  const response = await request.get("/api/jobs/fixture-python-developer/apply", { maxRedirects: 0 });
  expect(response.status()).toBe(302);
  expect(response.headers()["location"]).toBe("https://example.com/apply/fixture-python-developer");
});

test("filters narrow results and keep state in the URL", async ({ page }) => {
  await page.goto("/en/jobs?workplace=remote");
  await expect(page.getByText(/^3 jobs$/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Staff Nurse, ICU" })).toHaveCount(0);
});

test("a job without an application link shows no Apply button", async ({ page }) => {
  await page.goto("/en/jobs/fixture-no-apply-link");
  await expect(page.getByText("No application link is available for this job.")).toBeVisible();
  await expect(page.getByRole("link", { name: /Apply on/ })).toHaveCount(0);
});

test("an expired job is shown with a notice and is not indexable", async ({ page }) => {
  await page.goto("/en/jobs/fixture-expired-role");
  await expect(page.getByText("This job has expired.", { exact: false })).toBeVisible();
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
});

test("a search with no matches shows an empty state", async ({ page }) => {
  await page.goto("/en/jobs?q=zzzxqv-nothing");
  await expect(page.getByText("No jobs match these filters")).toBeVisible();
});
