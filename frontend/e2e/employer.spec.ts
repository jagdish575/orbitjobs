import { expect, test, type Browser, type Page } from "@playwright/test";
import { clearRedisKeys, linkFromMail, registerAndVerify, signInAdmin, uniqueEmail } from "./helpers";

// A real browser user agent: the view counter ignores headless browsers as bots.
const REAL_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36";
const DESCRIPTION =
  "Build and run the Python services behind our test robots. You will own features end to end, " +
  "work with FastAPI and PostgreSQL every day, and help a small team ship carefully. (test data)";

test.describe.configure({ mode: "serial" });

async function newPage(browser: Browser, userAgent?: string): Promise<Page> {
  return (await browser.newContext({ locale: "en-US", userAgent })).newPage();
}

test("employer posts a job, it goes live on verification, gets a view, and a recruiter joins", async ({ browser, page }) => {
  test.setTimeout(180_000);
  const run = `${Date.now()}`;
  const company = `E2E Hiring ${run} (test data)`;
  const ownerEmail = uniqueEmail("owner");
  // Deliberately long, as real titles often are.
  const title = `E2E Senior Platform Engineer, Developer Infrastructure and Reliability ${run}`;

  // 1. The employer registers; the company is pending.
  await registerAndVerify(page, "employer", ownerEmail, "Olivia Owner");
  await page.getByLabel("Company name").fill(company);
  await page.getByLabel("Company website").fill("https://example.com");
  await page.getByRole("button", { name: "Save company" }).click();
  await expect(page).toHaveURL(/\/en\/employer\/dashboard/);
  await expect(page.getByText("Under review")).toBeVisible();

  // 2. Posts a job: it passes its checks and waits for the company to be verified.
  await page.goto("/en/employer/jobs/new");
  await page.waitForLoadState("networkidle"); // typing before hydration would be lost
  await page.getByLabel("Job title").fill(title);
  await page.getByLabel("Description").fill(DESCRIPTION);
  await page.getByLabel("Workplace").selectOption("remote");
  await page.getByLabel("Employment type").selectOption("full_time");
  await page.getByLabel("Application link").fill(`https://example.com/?e2e=${run}`);
  await page.getByRole("button", { name: "Publish job" }).click();
  await expect(page).toHaveURL(/\/en\/employer\/jobs\/[0-9a-f-]{36}\?saved=1/);
  await expect(page.getByText("In review")).toBeVisible();
  await expect(page.getByText("It goes live when your company is verified.")).toBeVisible();
  const jobPath = new URL(page.url()).pathname;

  // 3. An admin verifies the company, which republishes the waiting job.
  const admin = await newPage(browser);
  await signInAdmin(admin);
  await admin.goto(`/en/admin/companies?q=${encodeURIComponent(`E2E Hiring ${run}`)}`);
  await admin.getByRole("link", { name: company }).click();
  await admin.waitForLoadState("networkidle");
  await admin.getByLabel("Verification").selectOption("verified");
  await admin.getByRole("button", { name: "Save company" }).click();
  await expect(admin.getByText("Saved.")).toBeVisible();
  await admin.context().close();

  await page.goto(jobPath);
  await expect(page.getByText("The job is live in search.")).toBeVisible();
  const listing = page.getByRole("link", { name: "View the public listing" });
  const publicPath = (await listing.getAttribute("href"))!;

  // Long titles and company names must not push the page wider than a phone.
  const phone = await (await browser.newContext({ viewport: { width: 375, height: 812 }, isMobile: true, hasTouch: true })).newPage();
  for (const path of ["/en", "/en/jobs", "/en/companies"]) {
    await phone.goto(path);
    const overflow = await phone.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, path).toBeLessThanOrEqual(0);
  }
  await phone.context().close();

  // 4. A visitor opens the job page; the employer sees the view.
  const visitor = await newPage(browser, REAL_UA);
  await visitor.goto(publicPath);
  await expect(visitor.getByRole("heading", { name: title })).toBeVisible();
  await visitor.waitForLoadState("networkidle");
  await visitor.context().close();
  await expect
    .poll(async () => {
      await page.goto("/en/employer/analytics?days=7");
      return page.getByRole("row", { name: new RegExp(title) }).getByRole("cell").nth(2).textContent();
    }, { timeout: 20_000 })
    .toBe("1");
  await expect(page.locator("body")).not.toContainText(/applicant/i);

  // 5. The owner invites a recruiter, who accepts and edits the job.
  const recruiterEmail = uniqueEmail("recruiter");
  await page.goto("/en/employer/team");
  await page.waitForLoadState("networkidle");
  await page.getByLabel("Email address").fill(recruiterEmail);
  await page.getByRole("button", { name: "Send invitation" }).click();
  await expect(page.getByText(`Invitation sent to ${recruiterEmail}.`)).toBeVisible();

  const recruiter = await newPage(browser);
  await registerAndVerify(recruiter, "candidate", recruiterEmail, "Rory Recruiter");
  const invite = new URL(await linkFromMail(recruiterEmail, "/en/team/accept"));
  await recruiter.goto(invite.pathname + invite.search);
  await recruiter.getByRole("button", { name: "Accept invitation" }).click();
  await expect(recruiter.getByText("You've joined the team.")).toBeVisible();
  await recruiter.goto(jobPath);
  await recruiter.waitForLoadState("networkidle");
  await recruiter.getByLabel("Job title").fill(`${title} (edited)`);
  await recruiter.getByRole("button", { name: "Save job" }).click();
  await expect(recruiter).toHaveURL(/\?saved=1/);
  await expect(recruiter.getByText("The job is live in search.")).toBeVisible();
  await expect(recruiter.getByLabel("Job title")).toHaveValue(`${title} (edited)`);
  await recruiter.context().close();

  // 6. The owner closes the job (this also keeps the shared e2e data as other specs expect it).
  await page.goto(jobPath);
  await page.waitForLoadState("networkidle");
  await page.getByRole("button", { name: "Close job" }).click();
  await page.getByRole("button", { name: "Yes, close it" }).click();
  await expect(page.getByText("Closed", { exact: true }).first()).toBeVisible();
  await clearRedisKeys("cache:stats:v1"); // the homepage figures are cached for 60 s
  await page.goto("/en/employer/analytics");
  await expect(page.getByRole("heading", { name: "Hiring history" })).toBeVisible();
  await expect(page.getByText(`${title} (edited)`).last()).toBeVisible();
});
