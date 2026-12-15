import { screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { JobRow } from "@/components/jobs/job-row";
import { StatsBand } from "@/components/home/stats-band";
import type { JobCard } from "@/lib/types";
import { renderIntl } from "./render";

vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a>,
}));

const job: JobCard = {
  slug: "python-dev-acme",
  title: "Python Developer",
  company: { name: "Acme", slug: "acme", logo_url: null },
  location_text: "Berlin, Germany",
  country: "DE",
  workplace_type: "hybrid",
  employment_type: "full_time",
  salary: null,
  posted_at: new Date().toISOString(),
  skills: ["Python", "FastAPI"],
};

describe("JobRow", () => {
  it("links to the job page and shows key facts", () => {
    renderIntl(<ul><JobRow job={job} /></ul>);
    expect(screen.getByRole("link", { name: "Python Developer" })).toHaveAttribute("href", "/jobs/python-dev-acme");
    expect(screen.getByText("Acme")).toBeInTheDocument();
    expect(screen.getByText("Hybrid")).toBeInTheDocument();
    expect(screen.getByText("Full-time")).toBeInTheDocument();
  });

  it("omits salary when the employer didn't publish one", () => {
    renderIntl(<ul><JobRow job={job} /></ul>);
    expect(screen.queryByTestId("salary")).toBeNull();
  });

  it("shows salary when present", () => {
    renderIntl(<ul><JobRow job={{ ...job, salary: { min: 60000, max: 80000, currency: "EUR", period: "year" } }} /></ul>);
    expect(screen.getByTestId("salary").textContent).toContain("€");
  });
});

describe("StatsBand", () => {
  it("renders real zeros instead of hiding them", () => {
    renderIntl(<StatsBand stats={{ active_jobs: 0, companies: 0, countries: 0, jobs_added_7d: 0 }} />);
    expect(screen.getAllByText("0")).toHaveLength(4);
  });

  it("formats numbers", () => {
    renderIntl(<StatsBand stats={{ active_jobs: 12500, companies: 3, countries: 2, jobs_added_7d: 410 }} />);
    expect(screen.getByText("12,500")).toBeInTheDocument();
  });
});
