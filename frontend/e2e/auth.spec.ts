import { expect, test } from "@playwright/test";
import { registerAndVerify, uniqueEmail } from "./helpers";

test("candidate registers, verifies, signs in and builds a profile past 50%", async ({ page }) => {
  const email = uniqueEmail("candidate");
  await registerAndVerify(page, "candidate", email, "Asha Verma");

  await page.getByRole("link", { name: "Build my profile" }).click();
  await expect(page).toHaveURL(/\/en\/candidate\/profile/);
  await page.getByLabel("Professional headline").fill("Data engineer building reliable pipelines");
  await page.getByLabel("Current job title").fill("Data Engineer");
  await page.getByLabel("Country").selectOption("IN");
  await page.getByLabel("City").fill("Pune");
  const skills = page.getByLabel("Skills", { exact: true });
  for (const skill of ["Python", "SQL", "Airflow"]) {
    await skills.fill(skill);
    await skills.press("Enter");
  }
  await page.getByLabel("Availability").selectOption("1_month");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByText("Changes saved")).toBeVisible();
  await expect(page.getByRole("status").filter({ hasText: "% complete" })).toHaveText("50% complete");

  await page.reload();
  await expect(page.getByLabel("City")).toHaveValue("Pune");
});

test("employer registers and submits a company for review", async ({ page }) => {
  const email = uniqueEmail("employer");
  await registerAndVerify(page, "employer", email, "Ravi Kumar");

  await page.getByLabel("Company name").fill("E2E Robotics (test data)");
  await page.getByLabel("Company website").fill("https://example.com");
  await page.getByRole("button", { name: "Save company" }).click();
  await expect(page).toHaveURL(/\/en\/employer\/dashboard/);
  await expect(page.getByText("Under review")).toBeVisible();
});

test("signed-out visitors are sent to sign in from protected areas", async ({ page }) => {
  await page.goto("/en/candidate/profile");
  await expect(page).toHaveURL(/\/en\/login\?next=/);
});

test("wrong password shows a generic error", async ({ page }) => {
  await page.goto("/en/login");
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password", { exact: true }).fill("not-the-password-1");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Incorrect email or password." })).toBeVisible();
});
