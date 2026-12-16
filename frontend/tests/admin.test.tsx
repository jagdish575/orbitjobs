import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AgentControls } from "@/components/admin/agent-controls";
import { SettingsForm } from "@/components/admin/settings-form";
import { SourceRun, SourceToggle } from "@/components/admin/source-table";

const apiFetch = vi.fn<(...args: unknown[]) => Promise<unknown>>(async () => ({}));
vi.mock("@/lib/api", () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args), ApiError: class extends Error {} }));
vi.mock("@/i18n/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));

const config = { state: "running", daily_target: 50, discovery_interval_minutes: 180, verify_interval_minutes: 1440, ai_daily_token_budget: 8000, updated_at: "" };

beforeEach(() => { apiFetch.mockClear(); apiFetch.mockImplementation(async () => ({})); });

describe("AgentControls", () => {
  it("disables pause when already paused and enables resume", () => {
    render(<AgentControls state="paused" />);
    expect(screen.getByRole("button", { name: "Pause" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Resume" })).toBeEnabled();
  });

  it("offers a manual run only while the agent is running", () => {
    const { unmount } = render(<AgentControls state="paused" />);
    expect(screen.getByRole("button", { name: "Run discovery now" })).toBeDisabled();
    unmount();
    render(<AgentControls state="running" />);
    expect(screen.getByRole("button", { name: "Run discovery now" })).toBeEnabled();
  });

  it("sends the action", async () => {
    render(<AgentControls state="running" />);
    fireEvent.click(screen.getByRole("button", { name: "Pause" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/agent/pause", { method: "POST" }));
  });
});

describe("SettingsForm", () => {
  it("rejects a daily target of 0 without calling the API", async () => {
    render(<SettingsForm config={config} />);
    fireEvent.change(screen.getByLabelText("Daily publish target"), { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    expect(await screen.findByText("Between 1 and 5000.")).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
  });

  it("saves valid settings", async () => {
    render(<SettingsForm config={config} />);
    fireEvent.change(screen.getByLabelText("Daily publish target"), { target: { value: "75" } });
    fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/agent", expect.objectContaining({ method: "PATCH", json: expect.objectContaining({ daily_target: 75 }) })));
  });
});

describe("SourceToggle", () => {
  it("patches the source", async () => {
    render(<SourceToggle id="s1" enabled={false} name="Acme" />);
    fireEvent.click(screen.getByRole("switch", { name: "Enable Acme" }));
    await waitFor(() => expect(apiFetch).toHaveBeenCalledWith("/admin/sources/s1", { method: "PATCH", json: { enabled: true } }));
  });
});

describe("source actions report refusals", () => {
  const refusal = () => new Error("This source requires attribution on every listing, which job pages do not show yet.");

  it("keeps the switch off and shows why when enabling is refused", async () => {
    apiFetch.mockImplementation(async () => { throw refusal(); });
    render(<SourceToggle id="s1" enabled={false} name="Remote OK" />);
    fireEvent.click(screen.getByRole("switch", { name: "Enable Remote OK" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("requires attribution");
    expect(screen.getByRole("switch", { name: "Enable Remote OK" })).toHaveAttribute("aria-checked", "false");
  });

  it("does not claim a refused run was queued", async () => {
    apiFetch.mockImplementation(async () => { throw refusal(); });
    render(<SourceRun id="s1" />);
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("requires attribution");
    expect(screen.queryByText("Queued")).not.toBeInTheDocument();
  });

  it("says queued when the run is accepted", async () => {
    render(<SourceRun id="s1" />);
    fireEvent.click(screen.getByRole("button", { name: "Run" }));
    expect(await screen.findByText("Queued")).toBeInTheDocument();
  });
});
