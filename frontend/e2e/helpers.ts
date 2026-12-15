import { expect, type Page } from "@playwright/test";

const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8026";
export const PASSWORD = "violet-orbit-tamarind-42";

export function uniqueEmail(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

/** Poll Mailpit for the newest message to `to` and return the first link containing `path`. */
export async function linkFromMail(to: string, path: string): Promise<string> {
  for (let i = 0; i < 30; i++) {
    const search = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`).then((r) => r.json());
    const id = search.messages?.[0]?.ID;
    if (id) {
      const message = await fetch(`${MAILPIT}/api/v1/message/${id}`).then((r) => r.json());
      const match = String(message.Text).match(new RegExp(`https?://\\S+${path}\\?token=[\\w-]+`));
      if (match) return match[0];
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`No ${path} email for ${to}`);
}

export async function registerAndVerify(page: Page, role: "candidate" | "employer", email: string, name: string) {
  await page.goto(`/en/register?role=${role}`);
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel(role === "employer" ? "Work email" : "Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your inbox" })).toBeVisible();

  const link = await linkFromMail(email, "/en/verify-email");
  await page.goto(new URL(link).pathname + new URL(link).search);
  await expect(page.getByText("Your email is confirmed.")).toBeVisible();
  await page.getByRole("link", { name: "Continue" }).click();

  await expect(page).toHaveURL(/\/en\/login\?next=%2Fonboarding|\/en\/login\?next=\/onboarding/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/en\/onboarding/);
}
