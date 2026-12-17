import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AlertForm } from "@/components/candidate/alert-form";
import { DigestCard } from "@/components/candidate/digest-card";
import { MatchPanel } from "@/components/candidate/match-panel";
import { NotificationSettings } from "@/components/candidate/notification-settings";
import { SaveButton } from "@/components/candidate/save-button";
import { TrackApplication } from "@/components/candidate/track-application";
import { UnsubscribeConfirm } from "@/components/candidate/unsubscribe-confirm";
import type { Match } from "@/lib/candidate";
import { renderIntl } from "./render";

const apiFetch = vi.fn<(...args: unknown[]) => Promise<unknown>>(async () => ({}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), apiFetch: (...a: unknown[]) => apiFetch(...a) }));
vi.mock("@/i18n/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
  Link: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a>,
}));

beforeEach(() => {
  apiFetch.mockClear();
  apiFetch.mockImplementation(async () => ({}));
});

const MATCH: Match = {
  available: true,
  percent: 82,
  factors: [
    { name: "skills", weight: 40, score: 0.75, detail: { matched: 6, total: 8 } },
    { name: "location", weight: 15, score: 1, detail: { kind: "remote_ok" } },
    { name: "experience", weight: 15, score: 0.5, detail: { years: 1, min: 3, max: 5 } },
  ],
  matching_skills: ["Python", "SQL"],
  missing_skills: ["Go", "Kubernetes"],
  note: "This compares your profile with the job's text; it is not a prediction of being hired.",
};

describe("MatchPanel", () => {
  it("explains the score", () => {
    renderIntl(<MatchPanel match={MATCH} />);
    expect(screen.getByText("82% match")).toBeInTheDocument();
    expect(screen.getByText("Skills: 6 of 8")).toBeInTheDocument();
    expect(screen.getByText("Go")).toBeInTheDocument();
    expect(screen.getByText("Python")).toBeInTheDocument();
    expect(screen.getByText(/it is not a prediction of being hired/)).toBeInTheDocument();
  });

  it("shows a hint instead of a number when there is too little data", () => {
    renderIntl(<MatchPanel match={{ available: false, hint: "add_skills_title" }} />);
    expect(screen.getByText("Add skills and a title to see match scores")).toBeInTheDocument();
    expect(screen.queryByText(/% match/)).not.toBeInTheDocument();
  });
});

describe("SaveButton", () => {
  it("saves and unsaves", async () => {
    renderIntl(<SaveButton slug="job-1" initial={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Save job" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/candidate/saved/job-1", { method: "PUT" }));
    expect(await screen.findByRole("button", { name: "Saved" })).toHaveAttribute("aria-pressed", "true");
  });

  it("rolls back when the request fails", async () => {
    apiFetch.mockImplementation(async () => { throw new Error("down"); });
    renderIntl(<SaveButton slug="job-1" initial={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Save job" }));
    expect(await screen.findByRole("button", { name: "Save job" })).toHaveAttribute("aria-pressed", "false");
  });
});

describe("TrackApplication", () => {
  it("asks after the Apply click and records nothing by itself", async () => {
    renderIntl(<TrackApplication slug="job-1" domain="jobs.example.com" initialStatus={null} />);
    expect(screen.queryByText("Did you apply?")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /Apply on jobs.example.com/ }));
    expect(screen.getByText("Did you apply?")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Track it" }));
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith("/candidate/applications/job-1", { method: "PUT", json: { status: "applied" } }),
    );
  });

  it("shows the tracked status", () => {
    renderIntl(<TrackApplication slug="job-1" domain="jobs.example.com" initialStatus="interviewing" />);
    expect(screen.getByRole("combobox", { name: "Application status" })).toHaveValue("interviewing");
  });
});

describe("AlertForm", () => {
  it("needs a name and offers four frequencies", async () => {
    renderIntl(<AlertForm query={{ q: "python" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Create alert" }));
    expect(await screen.findByText("Give the alert a name.")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
    const options = screen.getAllByRole("option").map((o) => o.textContent);
    expect(options).toEqual(["As soon as jobs are posted", "Daily", "Weekly", "Off"]);
  });

  it("creates the alert with the search filters", async () => {
    renderIntl(<AlertForm query={{ q: "python", country: "DE" }} />);
    fireEvent.change(screen.getByRole("textbox", { name: "Alert name" }), { target: { value: "Python in Germany" } });
    fireEvent.click(screen.getByRole("button", { name: "Create alert" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    expect(apiFetch.mock.calls[0]).toEqual([
      "/candidate/alerts",
      { method: "POST", json: { name: "Python in Germany", query: { q: "python", country: "DE" }, frequency: "daily", min_match: null } },
    ]);
  });
});

describe("NotificationSettings", () => {
  it("shows the opt-in defaults and saves changes", async () => {
    renderIntl(<NotificationSettings initial={{ digest: "off", reminders: false, alert_default: "daily" }} />);
    expect(screen.getByRole("combobox", { name: "Email digest of matching jobs" })).toHaveValue("off");
    expect(screen.getByRole("checkbox", { name: /profile reminders/ })).not.toBeChecked();
    fireEvent.change(screen.getByRole("combobox", { name: "Email digest of matching jobs" }), { target: { value: "weekly" } });
    fireEvent.click(screen.getByRole("button", { name: "Save email settings" }));
    await waitFor(() =>
      expect(apiFetch).toHaveBeenCalledWith("/candidate/notifications", { method: "PUT", json: { digest: "weekly", reminders: false, alert_default: "daily" } }),
    );
  });
});

describe("DigestCard", () => {
  it("turns the weekly digest on", async () => {
    renderIntl(<DigestCard />);
    fireEvent.click(screen.getByRole("button", { name: "Turn on weekly email" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/candidate/notifications", { method: "PUT", json: { digest: "weekly" } }));
    expect(await screen.findByText(/You'll get a weekly email/)).toBeInTheDocument();
  });
});

describe("UnsubscribeConfirm", () => {
  it("confirms and reports what was turned off", async () => {
    apiFetch.mockImplementation(async (path: unknown, init?: unknown) =>
      init ? { kind: "job_alert", scope: "a1" } : { kind: "job_alert", scope: "a1", valid: true },
    );
    renderIntl(<UnsubscribeConfirm token="tok" />);
    fireEvent.click(await screen.findByRole("button", { name: "Unsubscribe" }));
    expect(await screen.findByText("This alert is now off. You won't get its emails any more.")).toBeInTheDocument();
  });

  it("explains an invalid link", async () => {
    const { ApiError } = await import("@/lib/api");
    apiFetch.mockImplementation(async () => { throw new ApiError(400, "invalid_token", "bad"); });
    renderIntl(<UnsubscribeConfirm token="bad" />);
    expect(await screen.findByText("This unsubscribe link is not valid.")).toBeInTheDocument();
  });
});

describe("alertQueryFrom", () => {
  it("keeps only search filters", async () => {
    const { alertQueryFrom } = await import("@/lib/candidate");
    expect(alertQueryFrom({ q: "python", country: "DE", utm_source: "news", page: "2", sort: "newest", fbclid: "x" }))
      .toEqual({ q: "python", country: "DE" });
  });
});
