import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { JobActions } from "@/components/admin/job-actions";
import { JobHistory, JobTable } from "@/components/admin/job-table";
import { Spark } from "@/components/admin/spark";
import type { AdminJobDetail, AdminJobRow } from "@/lib/admin";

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
  apiFetch.mockClear();
  refresh.mockClear();
});

const row: AdminJobRow = {
  id: "j1",
  slug: "python-dev",
  title: "Python Developer",
  company: { name: "Acme", slug: "acme" },
  status: "needs_review",
  review_reason: "employer_unverified",
  origin: "employer",
  source_id: null,
  first_discovered_at: "2026-12-20T10:00:00Z",
  published_at: null,
};

describe("JobActions", () => {
  it("approves a job waiting for review", async () => {
    render(<JobActions id="j1" status="needs_review" />);
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/approve", { method: "POST" }));
    expect(refresh).toHaveBeenCalled();
  });

  it("offers expire and re-check for an open job, not approve", async () => {
    render(<JobActions id="j1" status="active" />);
    expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Expire" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/expire", { method: "POST" }));
    fireEvent.click(screen.getByRole("button", { name: "Re-check apply link" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/reverify", { method: "POST" }));
  });

  it("requires a reason to reject", async () => {
    render(<JobActions id="j1" status="needs_review" />);
    fireEvent.click(screen.getByRole("button", { name: "Reject…" }));
    fireEvent.click(screen.getByRole("button", { name: "Reject job" }));
    expect(await screen.findByText("Give a reason of at least 3 characters.")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: "Not a real vacancy" } });
    fireEvent.click(screen.getByRole("button", { name: "Reject job" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/reject", { method: "POST", json: { reason: "Not a real vacancy" } }));
  });

  it("asks for confirmation before deleting", async () => {
    render(<JobActions id="j1" status="active" />);
    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(apiFetch).not.toHaveBeenCalled();
    expect(screen.getByText(/hidden from search, the job page, alerts and recommendations/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Yes, delete" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/delete", { method: "POST" }));
  });

  it("offers only restore for a deleted job", async () => {
    render(<JobActions id="j1" status="deleted" />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Restore"]);
    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1/restore", { method: "POST" }));
  });

  it("shows the server's message when an action fails", async () => {
    apiFetch.mockRejectedValueOnce(new Error("A active job cannot be approved."));
    render(<JobActions id="j1" status="draft" />);
    fireEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("A active job cannot be approved.");
  });
});

describe("JobTable and JobHistory", () => {
  it("lists jobs with their status and reason", () => {
    render(<JobTable items={[row]} />);
    expect(screen.getByRole("link", { name: "Python Developer" })).toHaveAttribute("href", "/admin/jobs/j1");
    expect(screen.getByText("needs review")).toBeInTheDocument();
    expect(screen.getByText("employer unverified")).toBeInTheDocument();
  });

  it("renders the processing and verification history", () => {
    const detail: AdminJobDetail = {
      job: { ...row } as AdminJobDetail["job"],
      source_record: { id: "r1", external_id: "123", status: "ready", reject_reason: null, fetched_at: "2026-12-20T09:00:00Z", last_seen_at: "2026-12-20T09:00:00Z" },
      processing_logs: [{ step: "dedup", status: "skip", message: "possible duplicate of x (0.80)", created_at: "2026-12-20T09:01:00Z" }],
      verification_logs: [{ outcome: "ok", http_status: 200, detail: null, checked_at: "2026-12-20T09:02:00Z" }],
      duplicates: [],
    };
    render(<JobHistory detail={detail} />);
    expect(screen.getByText("possible duplicate of x (0.80)")).toBeInTheDocument();
    expect(screen.getByText("dedup")).toBeInTheDocument();
    expect(screen.getByText("200")).toBeInTheDocument();
    expect(screen.getByText("No duplicates recorded.")).toBeInTheDocument();
  });
});

describe("Spark", () => {
  it("draws a labelled line for the series", () => {
    render(<Spark label="Job page views, last 30 days" values={[0, 2, 5, 1]} />);
    expect(screen.getByRole("img", { name: "Job page views, last 30 days: total 8" })).toBeInTheDocument();
  });
});

describe("JobEditForm", () => {
  it("sends only the changed fields", async () => {
    const { JobEditForm } = await import("@/components/admin/job-actions");
    render(<JobEditForm id="j1" job={{ title: "Python Developer", location_text: "Berlin", country: "DE", application_url: "https://x.test/a", description: "d" }} />);
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Senior Python Developer" } });
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/jobs/j1", { method: "PATCH", json: { title: "Senior Python Developer" } }));
  });
});
