import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AcceptInvite } from "@/components/employer/accept-invite";
import { EmployerAnalytics } from "@/components/employer/analytics";
import { CloseJob, JobForm } from "@/components/employer/job-form";
import { JobStatusNote } from "@/components/employer/job-status";
import { TeamManager } from "@/components/employer/team-manager";
import { PageViewBeacon } from "@/components/jobs/page-view-beacon";
import type { EmployerStats, Team } from "@/lib/employer";
import { renderIntl } from "./render";

const { ApiError, apiFetch, push, refresh } = vi.hoisted(() => {
  class ApiError extends Error {
    constructor(public status: number, public code: string, message: string, public fields: Record<string, string> = {}) {
      super(message);
    }
  }
  return { ApiError, apiFetch: vi.fn<(path: string, init?: unknown) => Promise<unknown>>(async () => ({})), push: vi.fn(), refresh: vi.fn() };
});
vi.mock("@/lib/api", () => ({ apiFetch: (path: string, init?: unknown) => apiFetch(path, init), ApiError }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ push, refresh, replace: vi.fn() }),
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a>,
}));

beforeEach(() => {
  apiFetch.mockReset();
  apiFetch.mockImplementation(async () => ({}));
  push.mockReset();
  refresh.mockReset();
});

const categories = [{ slug: "software-development", name_key: "software-development", active_jobs: 3 }];

function fillValidJob() {
  fireEvent.change(screen.getByLabelText("Job title"), { target: { value: "Senior Python Developer" } });
  fireEvent.change(screen.getByLabelText("Description"), { target: { value: "x".repeat(130) } });
  fireEvent.change(screen.getByLabelText("Location"), { target: { value: "Berlin, Germany" } });
  fireEvent.change(screen.getByLabelText("Workplace"), { target: { value: "hybrid" } });
  fireEvent.change(screen.getByLabelText("Employment type"), { target: { value: "full_time" } });
  fireEvent.change(screen.getByLabelText("Application link"), { target: { value: "https://careers.acme.io/1" } });
}

describe("JobForm", () => {
  it("checks the fields before sending", async () => {
    renderIntl(<JobForm categories={categories} />);
    fireEvent.change(screen.getByLabelText("Job title"), { target: { value: "Dev" } });
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Too short" } });
    fireEvent.change(screen.getByLabelText("Application link"), { target: { value: "careers.acme.io" } });
    fireEvent.change(screen.getByLabelText("Salary from"), { target: { value: "90000" } });
    fireEvent.change(screen.getByLabelText("Salary up to"), { target: { value: "50000" } });
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }));
    expect(await screen.findByText("Write at least 120 characters.")).toBeInTheDocument();
    expect(screen.getByText("Enter a full link starting with https://")).toBeInTheDocument();
    expect(screen.getByText("The first number can't be more than the second.")).toBeInTheDocument();
    expect(screen.getByText("Add a location or a country, or choose remote.")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("posts a valid job and opens it", async () => {
    apiFetch.mockResolvedValueOnce({ id: "j1", status: "active", review_reason: null });
    renderIntl(<JobForm categories={categories} />);
    fillValidJob();
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/jobs", expect.objectContaining({ method: "POST" })));
    const body = (apiFetch.mock.calls[0][1] as { json: Record<string, unknown> }).json;
    expect(body).toMatchObject({ title: "Senior Python Developer", workplace_type: "hybrid", expires_in_days: 60, salary_min: null, category: null });
    await waitFor(() => expect(push).toHaveBeenCalledWith("/employer/jobs/j1?saved=1"));
  });

  it("shows the company-rejected message", async () => {
    apiFetch.mockRejectedValueOnce(new ApiError(403, "company_rejected", "x"));
    renderIntl(<JobForm categories={categories} />);
    fillValidJob();
    fireEvent.click(screen.getByRole("button", { name: "Publish job" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your company wasn't approved, so it can't post jobs.");
  });
});

describe("JobStatusNote", () => {
  it.each([
    ["draft", "apply_url_unreachable", "We couldn't open the application link."],
    ["draft", "duplicate", "This looks like a job that is already listed."],
    ["draft", "unsafe_apply_url", "This application link isn't allowed."],
    ["needs_review", "employer_unverified", "It goes live when your company is verified."],
    ["active", null, "The job is live in search."],
  ])("explains %s / %s", (status, reason, text) => {
    renderIntl(<JobStatusNote status={status} reason={reason} />);
    expect(screen.getByText(new RegExp(text.replace(/[.?]/g, "\\$&")))).toBeInTheDocument();
  });
});

describe("CloseJob", () => {
  it("confirms before closing", async () => {
    renderIntl(<CloseJob id="j1" />);
    fireEvent.click(screen.getByRole("button", { name: "Close job" }));
    expect(apiFetch).not.toHaveBeenCalled();
    expect(screen.getByText(/stops appearing in search/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Yes, close it" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/jobs/j1/close", { method: "POST" }));
  });
});

describe("EmployerAnalytics", () => {
  it("shows views, saves and Apply clicks, never applicants", () => {
    const stats: EmployerStats = {
      days: 30,
      totals: { views: 120, saves: 7, apply_clicks: 15 },
      jobs: [{ id: "j1", slug: "py", title: "Python Developer", status: "active", published_at: "2026-12-01T00:00:00Z", views: 120, saves: 7, apply_clicks: 15 }],
      series: Array.from({ length: 30 }, (_, i) => ({ day: `2026-12-${String(i + 1).padStart(2, "0")}`, views: 4, apply_clicks: i % 2 })),
    };
    const { container } = renderIntl(<EmployerAnalytics stats={stats} history={[]} />);
    expect(screen.getAllByText("Page views").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Saves").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Apply clicks").length).toBeGreaterThan(0);
    expect(screen.getByRole("img", { name: /Page views and Apply clicks per day/ })).toBeInTheDocument();
    expect(container.textContent?.toLowerCase()).not.toContain("applicant");
  });
});

const team: Team = {
  is_owner: true,
  members: [
    { user_id: "me", name: "Ravi Kumar", email: "ravi@acme.io", title: "Talent Lead", is_owner: true },
    { user_id: "u2", name: "Mia Lopez", email: "mia@acme.io", title: null, is_owner: false },
  ],
  invites: [{ id: "i1", email: "leo@example.com", expires_at: "2026-12-30T00:00:00Z", created_at: "2026-12-23T00:00:00Z" }],
};

describe("TeamManager", () => {
  it("lets owners invite, cancel invitations and remove members", async () => {
    renderIntl(<TeamManager team={team} selfId="me" />);
    fireEvent.change(screen.getByLabelText("Email address"), { target: { value: "new@example.com" } });
    fireEvent.click(screen.getByRole("button", { name: "Send invitation" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/team/invites", { method: "POST", json: { email: "new@example.com" } }));
    expect(await screen.findByText("Invitation sent to new@example.com.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel invitation" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/team/invites/i1", { method: "DELETE" }));
    fireEvent.click(screen.getByRole("button", { name: "Remove Mia Lopez" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/team/u2", { method: "DELETE" }));
    expect(screen.queryByRole("button", { name: "Remove Ravi Kumar" })).not.toBeInTheDocument();
  });

  it("shows recruiters the team without invite or remove", () => {
    renderIntl(<TeamManager team={{ ...team, is_owner: false, invites: [] }} selfId="u2" />);
    expect(screen.getByText("Mia Lopez")).toBeInTheDocument();
    expect(screen.queryByLabelText("Email address")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove/ })).not.toBeInTheDocument();
    expect(screen.getByText("Only owners can invite or remove people.")).toBeInTheDocument();
  });

  it("explains the last-owner rule", async () => {
    apiFetch.mockRejectedValueOnce(new ApiError(409, "last_owner", "x"));
    renderIntl(<TeamManager team={{ ...team, members: [team.members[0], { ...team.members[1], is_owner: true }] }} selfId="me" />);
    fireEvent.click(screen.getByRole("button", { name: "Remove Mia Lopez" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A company needs at least one owner.");
  });
});

describe("AcceptInvite", () => {
  it("shows the mismatch message", async () => {
    apiFetch.mockRejectedValueOnce(new ApiError(403, "invite_email_mismatch", "x"));
    renderIntl(<AcceptInvite token="t" signedIn />);
    fireEvent.click(screen.getByRole("button", { name: "Accept invitation" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("This invitation was sent to a different email address.");
  });

  it("joins the team", async () => {
    renderIntl(<AcceptInvite token="t" signedIn />);
    fireEvent.click(screen.getByRole("button", { name: "Accept invitation" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/employer/team/accept", { method: "POST", json: { token: "t" } }));
    expect(await screen.findByText("You've joined the team.")).toBeInTheDocument();
  });

  it("asks a visitor to sign in and come back", () => {
    renderIntl(<AcceptInvite token="abc" signedIn={false} />);
    expect(screen.getByRole("link", { name: "Sign in" })).toHaveAttribute("href", "/login?next=%2Fteam%2Faccept%3Ftoken%3Dabc");
  });
});

describe("PageViewBeacon", () => {
  it("reports one view of the job page", () => {
    const sendBeacon = vi.fn(() => true);
    Object.defineProperty(navigator, "sendBeacon", { value: sendBeacon, configurable: true });
    renderIntl(<PageViewBeacon slug="python-dev" />);
    expect(sendBeacon).toHaveBeenCalledWith("/api/jobs/python-dev/view");
  });
});
