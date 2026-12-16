import { expect, test, type Page } from "@playwright/test";

const ADMIN = { email: "admin@example.com", password: "obsidian-lantern-93" };

async function signInAdmin(page: Page) {
  await page.goto("/en/login");
  await page.getByLabel("Email").fill(ADMIN.email);
  await page.getByLabel("Password", { exact: true }).fill(ADMIN.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/en\/(onboarding|admin)/);
}

test("signed-out visitors are sent to sign in from /admin", async ({ page }) => {
  await page.goto("/en/admin");
  await expect(page).toHaveURL(/\/en\/login\?next=%2Fadmin|\/en\/login\?next=\/admin/);
});

test("admin pauses and resumes the agent", async ({ page }) => {
  await signInAdmin(page);
  await page.goto("/en/admin/agents");
  await expect(page.getByRole("heading", { name: "Discovery agent" })).toBeVisible();
  await page.getByRole("button", { name: "Pause" }).click();
  await expect(page.getByRole("button", { name: "Resume" })).toBeEnabled();
  await expect(page.getByRole("button", { name: "Pause" })).toBeDisabled();
  await page.getByRole("button", { name: "Resume" }).click();
  await expect(page.getByRole("button", { name: "Pause" })).toBeEnabled();
});

test("admin enables and disables a source", async ({ page }) => {
  await signInAdmin(page);
  await page.goto("/en/admin/agents/sources");
  const toggle = page.getByRole("switch", { name: "Enable Fixture Source (test data)" });
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
});

test("admin overview, runs and AI pages render", async ({ page }) => {
  await signInAdmin(page);
  await page.goto("/en/admin");
  await expect(page.getByText("Published today").first()).toBeVisible();
  await page.goto("/en/admin/agents/runs");
  await expect(page.getByRole("heading", { name: "Runs" })).toBeVisible();
  await page.goto("/en/admin/ai");
  await expect(page.getByText("not configured")).toBeVisible();
});
