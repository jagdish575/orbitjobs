import { createHmac } from "node:crypto";
import { expect, type Page } from "@playwright/test";

const MAILPIT = process.env.MAILPIT_URL ?? "http://localhost:8026";
export const PASSWORD = "violet-orbit-tamarind-42";

export function uniqueEmail(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 1e6)}@example.com`;
}

/** Poll Mailpit for the newest message to `to` that has a link containing `path`, and return that link. */
export async function linkFromMail(to: string, path: string): Promise<string> {
  for (let i = 0; i < 30; i++) {
    const search = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:${to}`)}`).then((r) => r.json());
    // Newest first; look past newer mail of another kind (an invite can precede the sign-up email).
    for (const { ID } of (search.messages ?? []).slice(0, 10)) {
      const message = await fetch(`${MAILPIT}/api/v1/message/${ID}`).then((r) => r.json());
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

/** Test-only authenticator key of the fixture admin (app/cli.py E2E_ADMIN_TOTP). */
export const E2E_ADMIN = { email: "admin@example.com", password: "obsidian-lantern-93", totp: process.env.E2E_ADMIN_TOTP ?? "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP" };

function base32(secret: string): Buffer {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const c of secret.replace(/=+$/, "").toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, "0");
  const bytes = bits.match(/.{8}/g) ?? [];
  return Buffer.from(bytes.map((b) => parseInt(b, 2)));
}

/** RFC 6238 code (SHA-1, 30 s, 6 digits) for the step containing `at`. */
export function totp(secret: string, at = Date.now()): string {
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 30_000)));
  const mac = createHmac("sha1", base32(secret)).update(counter).digest();
  const offset = mac[mac.length - 1] & 0x0f;
  const value = (mac.readUInt32BE(offset) & 0x7fffffff) % 1_000_000;
  return String(value).padStart(6, "0");
}

/** Signs the fixture admin in through /admin/login. A code works once, so if this step's code
 *  was already used by an earlier sign-in, wait for the next step and try again. */
export async function signInAdmin(page: Page) {
  await page.goto("/en/admin/login");
  await page.getByLabel("Email").fill(E2E_ADMIN.email);
  await page.getByLabel("Password", { exact: true }).fill(E2E_ADMIN.password);
  await page.getByRole("button", { name: "Continue" }).click();
  const code = page.getByLabel("6-digit code");
  await expect(code).toBeVisible();
  for (let attempt = 0; attempt < 2; attempt++) {
    await code.fill(totp(E2E_ADMIN.totp));
    await page.getByRole("button", { name: "Sign in" }).click();
    const done = await page.waitForURL(/\/en\/admin$/, { timeout: 5_000 }).then(() => true, () => false);
    if (done) return;
    await page.waitForTimeout(30_000 - (Date.now() % 30_000) + 500);
  }
  throw new Error("admin sign-in failed");
}

/** Removes cache keys from the e2e Redis DB (RESP over TCP, as in global-setup). */
export async function clearRedisKeys(...keys: string[]) {
  const { createConnection } = await import("node:net");
  const db = process.env.E2E_REDIS_DB ?? "2";
  const port = Number(process.env.E2E_REDIS_PORT ?? 6381);
  const part = (s: string) => `$${Buffer.byteLength(s)}\r\n${s}\r\n`;
  const command = `*2\r\n${part("SELECT")}${part(db)}*${keys.length + 1}\r\n${part("DEL")}${keys.map(part).join("")}`;
  await new Promise<void>((resolve, reject) => {
    const socket = createConnection({ host: "127.0.0.1", port }, () => socket.write(command));
    let data = "";
    socket.setTimeout(5000, () => socket.destroy(new Error("timeout")));
    socket.on("data", (chunk) => {
      data += chunk.toString();
      if (data.split("\r\n").filter(Boolean).length >= 2) socket.end();
    });
    socket.on("end", () => resolve());
    socket.on("error", reject);
  });
}
