import { fireEvent, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ResumeUpload } from "@/components/resume/resume-upload";
import { ReviewForm } from "@/components/resume/review-form";
import type { Extraction } from "@/lib/candidate";
import type { CandidateProfile } from "@/lib/types";
import { renderIntl } from "./render";

const apiFetch = vi.fn<(...args: unknown[]) => Promise<unknown>>(async () => ({}));
vi.mock("@/lib/api", async (orig) => ({ ...(await orig<typeof import("@/lib/api")>()), apiFetch: (...a: unknown[]) => apiFetch(...a) }));
const uploadResume = vi.fn<(...args: unknown[]) => Promise<unknown>>();
vi.mock("@/lib/candidate", async (orig) => ({ ...(await orig<typeof import("@/lib/candidate")>()), uploadResume: (...a: unknown[]) => uploadResume(...a) }));
vi.mock("@/i18n/navigation", () => ({ useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }), Link: ({ children, href }: { children: React.ReactNode; href: string }) => <a href={href}>{children}</a> }));

const current = {
  full_name: "Jane Doe", email: "jane@example.com", photo_url: null, completion_percent: 30,
  headline: null, phone: null, country: "DE", city: null, current_title: "Developer", years_experience: null,
  summary: null, experience: [], education: [], certifications: [], projects: [], skills: ["Go"],
  portfolio_url: null, linkedin_url: null, github_url: null, preferred_titles: [], preferred_industries: [],
  preferred_countries: [], preferred_salary_min: null, preferred_salary_currency: null, preferred_salary_period: null,
  employment_types: [], workplace_types: [], availability: null,
} as unknown as CandidateProfile;

function extraction(overrides: Partial<Extraction> = {}): Extraction {
  return {
    resume_id: "r1", status: "pending", ai_used: false, ai_unavailable: false, scan_status: "clean", current,
    sources: { current_title: "rules", phone: "rules", skills: "rules" },
    fields: { current_title: "Senior Python Developer", phone: "+49301234567", skills: ["Python", "SQL"], experience: [] },
    ...overrides,
  };
}

beforeEach(() => {
  apiFetch.mockClear();
  apiFetch.mockImplementation(async () => current);
  uploadResume.mockReset();
});

describe("ReviewForm", () => {
  it("shows the review heading", () => {
    renderIntl(<ReviewForm extraction={extraction()} onDone={() => {}} />);
    expect(screen.getByRole("heading", { name: "Review your extracted information before saving." })).toBeInTheDocument();
  });

  it("ticks empty profile fields and leaves filled ones unticked", () => {
    renderIntl(<ReviewForm extraction={extraction()} onDone={() => {}} />);
    expect(screen.getByRole("checkbox", { name: "Use this: Phone" })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: "Use this: Current job title" })).not.toBeChecked();
  });

  it("sends only ticked fields, with lists added by default", async () => {
    renderIntl(<ReviewForm extraction={extraction()} onDone={() => {}} />);
    fireEvent.click(screen.getByRole("button", { name: "Save to profile" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    const [path, init] = apiFetch.mock.calls[0] as [string, { json: { fields: Record<string, unknown>; lists: Record<string, string> } }];
    expect(path).toBe("/candidate/resumes/r1/apply");
    expect(init.json.fields).toEqual({ phone: "+49301234567", skills: ["Python", "SQL"] });
    expect(init.json.lists).toEqual({ skills: "add" });
  });

  it("edits a value before saving", async () => {
    renderIntl(<ReviewForm extraction={extraction()} onDone={() => {}} />);
    fireEvent.change(screen.getByRole("textbox", { name: "Phone" }), { target: { value: "+49 30 999" } });
    fireEvent.click(screen.getByRole("button", { name: "Save to profile" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    const init = apiFetch.mock.calls[0][1] as { json: { fields: Record<string, unknown> } };
    expect(init.json.fields.phone).toBe("+49 30 999");
  });

  it("can replace a list instead of adding to it", async () => {
    renderIntl(<ReviewForm extraction={extraction()} onDone={() => {}} />);
    fireEvent.click(screen.getByRole("radio", { name: "Replace my skills" }));
    fireEvent.click(screen.getByRole("button", { name: "Save to profile" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalled());
    expect((apiFetch.mock.calls[0][1] as { json: { lists: Record<string, string> } }).json.lists.skills).toBe("replace");
  });

  it("explains an unscanned file and unavailable AI", () => {
    renderIntl(<ReviewForm extraction={extraction({ scan_status: "skipped", ai_unavailable: true })} onDone={() => {}} />);
    expect(screen.getByText(/was not scanned for viruses/)).toBeInTheDocument();
    expect(screen.getByText(/AI help is unavailable today/)).toBeInTheDocument();
  });

  it("marks fields that came from AI", () => {
    renderIntl(<ReviewForm extraction={extraction({ ai_used: true, sources: { phone: "ai" } })} onDone={() => {}} />);
    expect(screen.getAllByText("Suggested by AI").length).toBeGreaterThan(0);
  });
});

describe("ResumeUpload", () => {
  it.each([
    ["infected", "The file failed the virus scan and was deleted."],
    ["scan_unavailable", "Uploads are paused because the virus scanner is unavailable. Try again later."],
    ["macros", "The document contains macros. Save it as a regular .docx file."],
  ])("shows the message for %s", async (code, message) => {
    const { ApiError } = await import("@/lib/api");
    uploadResume.mockRejectedValueOnce(new ApiError(422, code, "server text"));
    renderIntl(<ResumeUpload onUploaded={() => {}} />);
    const file = new File(["%PDF-1.7"], "cv.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Choose a resume file"), { target: { files: [file] } });
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
  });

  it("asks before sending the text to AI", async () => {
    uploadResume.mockResolvedValueOnce({ resume: {}, extraction: extraction() });
    const done = vi.fn();
    renderIntl(<ResumeUpload onUploaded={done} />);
    expect(screen.getByRole("checkbox", { name: /Use AI to improve extraction/ })).not.toBeChecked();
    fireEvent.click(screen.getByRole("checkbox", { name: /Use AI to improve extraction/ }));
    const file = new File(["%PDF-1.7"], "cv.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Choose a resume file"), { target: { files: [file] } });
    await waitFor(() => expect(done).toHaveBeenCalled());
    expect(uploadResume).toHaveBeenCalledWith(file, true);
  });
});
