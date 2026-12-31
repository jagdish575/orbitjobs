import { expect, test, type Browser, type Page } from "@playwright/test";
import { E2E_ADMIN, PASSWORD, registerAndVerify, signInAdmin, uniqueEmail } from "./helpers";

// One admin sign-in for the whole file: an authenticator code can be used only once.
test.describe.configure({ mode: "serial" });
let admin: Page;

test.beforeAll(async ({ browser }: { browser: Browser }) => {
  admin = await (await browser.newContext({ locale: "en-US" })).newPage();
  await signInAdmin(admin);
});

test.afterAll(async () => {
  await admin.context().close();
});

test("signed-out visitors are sent to the admin sign-in", async ({ page }) => {
  await page.goto("/en/admin");
  await expect(page).toHaveURL(/\/en\/admin\/login$/);
});

test("an admin signed in through the public login is sent to the admin sign-in", async ({ page }) => {
  await page.goto("/en/login");
  await page.getByLabel("Email").fill(E2E_ADMIN.email);
  await page.getByLabel("Password", { exact: true }).fill(E2E_ADMIN.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.waitForURL(/\/en\/(onboarding|admin|candidate|employer)/);
  await page.goto("/en/admin");
  await expect(page).toHaveURL(/\/en\/admin\/login$/);
  const status = await page.request.get("/api/admin/overview");
  expect(status.status()).toBe(403);
});

test("overview, jobs, runs and AI pages render", async () => {
  await admin.goto("/en/admin");
  await expect(admin.getByText("Waiting for review")).toBeVisible();
  await expect(admin.getByRole("img", { name: /Job page views, last 30 days/ })).toBeVisible();
  await admin.goto("/en/admin/jobs");
  await expect(admin.getByRole("heading", { name: "Jobs" })).toBeVisible();
  await admin.goto("/en/admin/agents/runs");
  await expect(admin.getByRole("heading", { name: "Runs" })).toBeVisible();
  await admin.goto("/en/admin/ai");
  await expect(admin.getByText("not configured")).toBeVisible();
  await admin.goto("/en/admin/system");
  await expect(admin.getByRole("region", { name: "Database" })).toContainText("OK");
});

test("admin pauses and resumes the agent", async () => {
  await admin.goto("/en/admin/agents");
  await expect(admin.getByRole("heading", { name: "Discovery agent" })).toBeVisible();
  await admin.getByRole("button", { name: "Pause" }).click();
  await expect(admin.getByRole("button", { name: "Resume" })).toBeEnabled();
  await expect(admin.getByRole("button", { name: "Pause" })).toBeDisabled();
  await admin.getByRole("button", { name: "Resume" }).click();
  await expect(admin.getByRole("button", { name: "Pause" })).toBeEnabled();
});

test("admin enables and disables a source", async () => {
  await admin.goto("/en/admin/agents/sources");
  const toggle = admin.getByRole("switch", { name: "Enable Fixture Source (test data)" });
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-checked", "false");
});

test("a suspended user cannot sign in until reactivated", async ({ page }) => {
  const email = uniqueEmail("suspend");
  await registerAndVerify(page, "candidate", email, "Sam Suspend");
  await page.context().clearCookies();

  await admin.goto(`/en/admin/users?q=${encodeURIComponent(email)}`);
  await admin.getByRole("link", { name: "Sam Suspend" }).click();
  await admin.getByRole("button", { name: "Suspend…" }).click();
  await admin.getByLabel("Reason").fill("E2E check of suspension");
  await admin.getByRole("button", { name: "Suspend account" }).click();
  await expect(admin.getByRole("button", { name: "Reactivate" })).toBeVisible();

  const signIn = async () => {
    await page.goto("/en/login");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
  };
  await signIn();
  await expect(page.getByRole("alert").filter({ hasText: "This account is suspended." })).toBeVisible();

  await admin.getByRole("button", { name: "Reactivate" }).click();
  await expect(admin.getByRole("button", { name: "Suspend…" })).toBeVisible();
  await signIn();
  await expect(page).toHaveURL(/\/en\/onboarding/);
});

test("a deleted job disappears from search and comes back on restore", async ({ page }) => {
  await admin.goto("/en/admin/jobs?q=fixture-support-specialist");
  await admin.getByRole("link", { name: "Customer Support Specialist" }).click();
  await admin.getByRole("button", { name: "Delete" }).click();
  await admin.getByRole("button", { name: "Yes, delete" }).click();
  await expect(admin.getByRole("button", { name: "Restore" })).toBeVisible();
  try {
    const gone = await page.goto("/en/jobs/fixture-support-specialist");
    expect(gone?.status()).toBe(404);
    await page.goto("/en/jobs?q=Customer%20Support%20Specialist");
    await expect(page.getByRole("link", { name: "Customer Support Specialist" })).toHaveCount(0);
  } finally {
    await admin.getByRole("button", { name: "Restore" }).click();
    await expect(admin.getByRole("button", { name: "Delete" })).toBeVisible();
  }
  await page.goto("/en/jobs/fixture-support-specialist");
  await expect(page.getByRole("heading", { name: "Customer Support Specialist" })).toBeVisible();
});
