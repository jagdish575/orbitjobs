import { execFileSync } from "node:child_process";
import { expect, test } from "@playwright/test";
import { registerAndVerify, uniqueEmail } from "./helpers";

const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8026";

/** A minimal, valid one-page PDF with real text, so the backend can scan and parse it. */
function resumePdf(lines: string[]): Buffer {
  const escape = (s: string) => s.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
  const stream = ["BT", "/F1 11 Tf", "14 TL", "72 760 Td", ...lines.map((l) => `(${escape(l)}) '`), "ET"].join("\n");
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${Buffer.byteLength(stream)} >>\nstream\n${stream}\nendstream`,
  ];
  let body = "%PDF-1.4\n";
  const offsets: number[] = [];
  objects.forEach((o, i) => {
    offsets.push(Buffer.byteLength(body));
    body += `${i + 1} 0 obj\n${o}\nendobj\n`;
  });
  const xref = Buffer.byteLength(body);
  body += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((o) => `${String(o).padStart(10, "0")} 00000 n \n`).join("")}`;
  body += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`;
  return Buffer.from(body, "latin1");
}

/** Newest email to `to` whose text contains `needle`. */
async function mailContaining(to: string, needle: string): Promise<string> {
  for (let i = 0; i < 40; i++) {
    const search = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`).then((r) => r.json());
    for (const m of search.messages ?? []) {
      const message = await fetch(`${MAILPIT}/api/v1/message/${m.ID}`).then((r) => r.json());
      if (String(message.Text).includes(needle)) return String(message.Text);
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`No email to ${to} containing ${needle}`);
}

function runAlerts() {
  execFileSync("uv", ["run", "python", "-m", "app.cli", "e2e-run-alerts"], {
    cwd: "../backend",
    env: {
      ...process.env,
      ENV: "test",
      EURI_API_KEY: "",
      DATABASE_URL: process.env.E2E_DATABASE_URL ?? "postgresql+psycopg://joborbit:joborbit_dev@localhost:5434/joborbit_e2e",
      REDIS_URL: `redis://localhost:6381/${process.env.E2E_REDIS_DB ?? "2"}`,
    },
    stdio: "pipe",
  });
}

test("candidate: resume to profile, match, save, track, alert email and one-click unsubscribe", async ({ page }) => {
  test.setTimeout(120_000);
  const email = uniqueEmail("cand-p3");
  await registerAndVerify(page, "candidate", email, "Mira Schmidt");

  // Resume: upload, review, save only what is ticked.
  await page.goto("/en/candidate/resume");
  await page.getByLabel("Choose a resume file").setInputFiles({
    name: "mira-schmidt.pdf",
    mimeType: "application/pdf",
    buffer: resumePdf([
      "Mira Schmidt", "Senior Python Developer", "Berlin, Germany", "mira@example.com | +49 30 5550123",
      "Summary", "Backend engineer building APIs.", "Experience", "Python Developer - Acme GmbH",
      "Jan 2020 - Present", "Skills", "Python, FastAPI, SQL",
    ]),
  });
  await expect(page.getByRole("heading", { name: "Review your extracted information before saving." })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: "Use this: Phone" })).toBeChecked();
  await page.getByRole("button", { name: "Save to profile" }).click();
  await expect(page.getByText("Saved to your profile.").first()).toBeVisible();
  await page.goto("/en/candidate/profile");
  await expect(page.getByLabel("Phone")).toHaveValue("+49305550123");
  await expect(page.getByLabel("Current job title")).toHaveValue("Senior Python Developer");

  // Match and save from the job page.
  await page.goto("/en/jobs/fixture-python-developer");
  await expect(page.getByText(/\d+% match/).first()).toBeVisible();
  await expect(page.getByText("This compares your profile with the job's text; it is not a prediction of being hired.")).toBeVisible();
  await page.getByRole("button", { name: "Save job" }).click();
  await expect(page.getByRole("button", { name: "Saved" })).toBeVisible();
  await page.goto("/en/candidate/saved");
  await expect(page.getByRole("link", { name: "Senior Python Developer" })).toBeVisible();

  // Apply goes to the employer; we only ask afterwards whether to track it.
  await page.goto("/en/jobs/fixture-python-developer");
  const popup = page.waitForEvent("popup");
  await page.getByRole("link", { name: /Apply on/ }).click();
  await (await popup).close();
  await page.getByRole("button", { name: "Track it" }).click();
  await expect(page.getByRole("combobox", { name: "Application status" })).toHaveValue("applied");
  await page.goto("/en/candidate/applications");
  await expect(page.getByRole("link", { name: "Senior Python Developer" })).toBeVisible();

  // Alert from a search, delivered through the real queue and SMTP into Mailpit.
  await page.goto("/en/jobs?q=fixture+alert");
  await page.getByText("Create alert from this search").click();
  await page.getByLabel("Alert name").fill("Fixture alerts");
  await page.getByLabel("How often").selectOption("instant");
  await page.getByRole("button", { name: "Create alert" }).click();
  await expect(page.getByText("Alert created.")).toBeVisible();
  runAlerts();
  const text = await mailContaining(email, "/email/unsubscribe?token=");
  expect(text).toContain("Fixture alert job");
  const link = text.match(/https?:\/\/\S+\/email\/unsubscribe\?token=[\w.-]+/)![0];
  await page.goto(new URL(link).pathname + new URL(link).search);
  await page.getByRole("button", { name: "Unsubscribe" }).click();
  await expect(page.getByText("This alert is now off. You won't get its emails any more.")).toBeVisible();
  await page.goto("/en/candidate/alerts");
  await expect(page.getByRole("combobox", { name: "How often: Fixture alerts" })).toHaveValue("off");
});

test("resume page refuses a file that is not a resume", async ({ page }) => {
  await registerAndVerify(page, "candidate", uniqueEmail("cand-bad"), "Bad File");
  await page.goto("/en/candidate/resume");
  await page.getByLabel("Choose a resume file").setInputFiles({ name: "photo.pdf", mimeType: "application/pdf", buffer: Buffer.from("\x89PNG not a pdf") });
  await expect(page.getByText("Upload a PDF or a Word (.docx) file.")).toBeVisible();
});
