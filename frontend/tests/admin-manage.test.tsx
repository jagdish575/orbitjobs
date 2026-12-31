import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CompanyAdminForm } from "@/components/admin/company-admin";
import { SuppressionLift, TemplatePreview } from "@/components/admin/email-admin";
import { SystemCards } from "@/components/admin/system-cards";
import { UserActions } from "@/components/admin/user-actions";
import type { AdminUser, SystemStatus } from "@/lib/admin";

const { apiFetch, refresh } = vi.hoisted(() => ({
  apiFetch: vi.fn<(path: string, init?: unknown) => Promise<unknown>>(async () => ({})),
  refresh: vi.fn(),
}));
vi.mock("@/lib/api", () => ({ apiFetch: (path: string, init?: unknown) => apiFetch(path, init), ApiError: class extends Error {} }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ refresh, push: vi.fn(), replace: vi.fn() }),
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a>,
}));

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(async () => ({}));
  refresh.mockClear();
});

const jane: AdminUser = {
  id: "u1",
  email: "jane@example.com",
  full_name: "Jane Doe",
  roles: ["candidate"],
  status: "active",
  email_verified: true,
  mfa_enabled: false,
  created_at: "2026-12-01T00:00:00Z",
};

describe("UserActions", () => {
  it("needs a reason to suspend", async () => {
    render(<UserActions user={jane} selfId="me" canManageAdmins={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Suspend…" }));
    fireEvent.click(screen.getByRole("button", { name: "Suspend account" }));
    expect(await screen.findByText("Give a reason of at least 3 characters.")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Spam postings" } });
    fireEvent.click(screen.getByRole("button", { name: "Suspend account" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/users/u1/suspend", { method: "POST", json: { reason: "Spam postings" } }));
  });

  it("needs a reason and a confirmation to delete", async () => {
    render(<UserActions user={jane} selfId="me" canManageAdmins={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Delete…" }));
    expect(screen.getByText(/removes their name, email, profile and resumes/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    expect(await screen.findByText("Give a reason of at least 3 characters.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Asked by email" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete account" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/users/u1/delete", { method: "POST", json: { reason: "Asked by email" } }));
  });

  it("shows no actions on your own account", () => {
    render(<UserActions user={{ ...jane, id: "me" }} selfId="me" canManageAdmins />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.getByText("This is your account. Another administrator can change it.")).toBeInTheDocument();
  });

  it("shows no actions on a super admin", () => {
    render(<UserActions user={{ ...jane, roles: ["admin", "super_admin"] }} selfId="me" canManageAdmins />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.getByText(/managed with the command line/)).toBeInTheDocument();
  });

  it("offers admin rights only to super admins", () => {
    const { unmount } = render(<UserActions user={jane} selfId="me" canManageAdmins={false} />);
    expect(screen.queryByRole("button", { name: "Make admin" })).not.toBeInTheDocument();
    unmount();
    render(<UserActions user={jane} selfId="me" canManageAdmins />);
    expect(screen.getByRole("button", { name: "Make admin" })).toBeInTheDocument();
  });

  it("reactivates a suspended account", async () => {
    render(<UserActions user={{ ...jane, status: "suspended" }} selfId="me" canManageAdmins={false} />);
    expect(screen.queryByRole("button", { name: "Suspend…" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reactivate" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/users/u1/reactivate", { method: "POST" }));
  });
});

describe("TemplatePreview", () => {
  it("loads the chosen template in the chosen language", async () => {
    apiFetch.mockResolvedValue({ kind: "welcome", locale: "de", subject: "Willkommen", html: "<p>Hallo</p>", text: "Hallo" });
    render(<TemplatePreview kinds={["welcome", "job_alert"]} locales={["en", "de"]} />);
    fireEvent.change(screen.getByLabelText("Language"), { target: { value: "de" } });
    await waitFor(() => expect(apiFetch).toHaveBeenLastCalledWith("/admin/email/templates/welcome?locale=de", undefined));
    expect(await screen.findByText("Willkommen")).toBeInTheDocument();
    const frame = screen.getByTitle("Email preview") as HTMLIFrameElement;
    expect(frame.getAttribute("sandbox")).toBe("");
    expect(frame.getAttribute("srcdoc")).toContain("Hallo");
  });
});

describe("SuppressionLift", () => {
  it("lifts a suppression", async () => {
    render(<SuppressionLift id="s1" email="bounce@example.com" />);
    fireEvent.click(screen.getByRole("button", { name: "Allow email to bounce@example.com again" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/email/suppressions/s1", { method: "DELETE" }));
  });
});

describe("SystemCards", () => {
  it("shows down and off states instead of failing", () => {
    const status: SystemStatus = {
      database: { status: "ok", size_bytes: 10_485_760, tables: { users: 3, jobs: 10 } },
      redis: { status: "down" },
      worker: { status: "unknown", last_seen_s: null },
      queues: { celery: null, emails_queued: 4 },
      clamav: { status: "down" },
      smtp: { configured: true, host: "localhost", port: 1026, uses_login: false, tls: false },
      storage: { media_bytes: null, resume_bytes: 2048 },
      recent_errors: { agent: [], email: [{ kind: "job_alert", last_error: "550 no such user", created_at: "2026-12-20T10:00:00Z" }] },
    };
    render(<SystemCards status={status} />);
    expect(screen.getByRole("region", { name: "Redis" })).toHaveTextContent("Down");
    expect(screen.getByRole("region", { name: "Virus scanner" })).toHaveTextContent("Down");
    expect(screen.getByRole("region", { name: "Database" })).toHaveTextContent("10.0 MB");
    expect(screen.getByText("550 no such user")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Storage" })).toHaveTextContent("No folder");
  });
});

describe("CompanyAdminForm", () => {
  it("patches only changed fields, including the status", async () => {
    render(<CompanyAdminForm company={{ id: "c1", name: "Acme", website: "https://acme.io", industry: null, country: "US", city: null, description: null, verification_status: "verified" }} />);
    fireEvent.change(screen.getByLabelText("Verification"), { target: { value: "rejected" } });
    expect(screen.getByText(/Live employer jobs go back to review/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save company" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/companies/c1", { method: "PATCH", json: { verification_status: "rejected" } }));
  });
});

describe("UserEmailPrefs", () => {
  it("loads the settings only when asked, then saves them", async () => {
    const { UserEmailPrefs } = await import("@/components/admin/email-admin");
    apiFetch.mockResolvedValue({ digest: "off", reminders: false, alert_default: "daily" });
    render(<UserEmailPrefs userId="u1" />);
    expect(apiFetch).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Show email settings" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/email/users/u1/preferences", undefined));
    fireEvent.change(await screen.findByLabelText("Job digest"), { target: { value: "weekly" } });
    fireEvent.click(screen.getByRole("button", { name: "Save email settings" }));
    await waitFor(() => expect(apiFetch).toHaveBeenLastCalledWith("/admin/email/users/u1/preferences", { method: "PUT", json: { digest: "weekly", reminders: false, alert_default: "daily" } }));
  });
});
