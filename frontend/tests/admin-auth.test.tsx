import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdminLogin } from "@/components/admin/admin-login";
import { AdminNav } from "@/components/admin/admin-nav";

const { ApiError, apiFetch, replace } = vi.hoisted(() => {
  class ApiError extends Error {
    constructor(public status: number, public code: string, message: string) {
      super(message);
    }
  }
  return { ApiError, apiFetch: vi.fn<(path: string, init?: unknown) => Promise<unknown>>(), replace: vi.fn() };
});
vi.mock("@/lib/api", () => ({ apiFetch: (path: string, init?: unknown) => apiFetch(path, init), ApiError }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ replace, refresh: vi.fn(), push: vi.fn() }),
  usePathname: () => "/admin",
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a>,
}));

const URI = "otpauth://totp/JobOrbit%20AI:root%40example.com?secret=JBSWY3DPEHPK3PXP&issuer=JobOrbit%20AI";

function signIn() {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "root@example.com" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "obsidian-lantern-93" } });
  fireEvent.click(screen.getByRole("button", { name: "Continue" }));
}

beforeEach(() => {
  apiFetch.mockReset();
  replace.mockReset();
});

describe("AdminLogin", () => {
  it("enrols an authenticator on first sign-in, showing the QR code and the key", async () => {
    apiFetch.mockResolvedValueOnce({ mfa: "setup", secret: "JBSWY3DPEHPK3PXP", uri: URI }).mockResolvedValueOnce({ status: "signed_in" });
    render(<AdminLogin />);
    signIn();
    expect(await screen.findByText("JBSW Y3DP EHPK 3PXP")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /QR code/ })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("6-digit code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Turn on and sign in" }));
    await waitFor(() => expect(apiFetch).toHaveBeenLastCalledWith("/admin/auth/mfa/setup", { json: { code: "123456" } }));
    expect(apiFetch).toHaveBeenNthCalledWith(1, "/admin/auth/login", { json: { email: "root@example.com", password: "obsidian-lantern-93" } });
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin"));
  });

  it("asks an enrolled admin for a code and shows a wrong-code message", async () => {
    apiFetch
      .mockResolvedValueOnce({ mfa: "required" })
      .mockRejectedValueOnce(new ApiError(400, "invalid_code", "x"))
      .mockResolvedValueOnce({ status: "signed_in" });
    render(<AdminLogin />);
    signIn();
    const code = await screen.findByLabelText("6-digit code");
    expect(screen.queryByText(/JBSW/)).not.toBeInTheDocument();
    fireEvent.change(code, { target: { value: "000000" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("That code is not valid. Try the current one from your app.");
    expect(replace).not.toHaveBeenCalled();
    fireEvent.change(code, { target: { value: "654321" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(apiFetch).toHaveBeenLastCalledWith("/admin/auth/mfa", { json: { code: "654321" } }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/admin"));
  });

  it("refuses a code that is not 6 digits without calling the API", async () => {
    apiFetch.mockResolvedValueOnce({ mfa: "required" });
    render(<AdminLogin />);
    signIn();
    fireEvent.change(await screen.findByLabelText("6-digit code"), { target: { value: "12ab" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Enter the 6 digits from your authenticator app.")).toBeInTheDocument();
    expect(apiFetch).toHaveBeenCalledTimes(1);
  });

  it("goes back to the password step when the sign-in has expired", async () => {
    apiFetch.mockResolvedValueOnce({ mfa: "required" }).mockRejectedValueOnce(new ApiError(401, "sign_in_expired", "x"));
    render(<AdminLogin />);
    signIn();
    fireEvent.change(await screen.findByLabelText("6-digit code"), { target: { value: "123456" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your sign-in timed out. Enter your password again.");
    expect(screen.getByLabelText("Password")).toBeInTheDocument();
  });

  it("shows the generic message for a wrong password", async () => {
    apiFetch.mockRejectedValueOnce(new ApiError(401, "invalid_credentials", "x"));
    render(<AdminLogin />);
    signIn();
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
  });
});

describe("AdminNav", () => {
  it("shows only the sections an admin may use", () => {
    render(<AdminNav permissions={["overview.view", "jobs.moderate", "companies.manage", "users.manage", "email.view", "audit.view"]} email="mod@example.com" />);
    expect(screen.getByRole("link", { name: "Overview" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Discovery agent" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "AI provider" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sources" })).not.toBeInTheDocument();
  });

  it("shows the agent and AI sections to a super admin", () => {
    render(<AdminNav permissions={["overview.view", "agent.control", "ai.view", "system.view"]} email="root@example.com" />);
    expect(screen.getByRole("link", { name: "Discovery agent" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "AI provider" })).toBeInTheDocument();
    expect(screen.getByText("root@example.com")).toBeInTheDocument();
  });
});
