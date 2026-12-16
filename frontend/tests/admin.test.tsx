import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AgentControls } from "@/components/admin/agent-controls";
import { SettingsForm } from "@/components/admin/settings-form";
import { SourceToggle } from "@/components/admin/source-table";

const apiFetch = vi.fn();
vi.mock("@/lib/api", () => ({ apiFetch: (...args: unknown[]) => apiFetch(...args), ApiError: class extends Error {} }));
vi.mock("@/i18n/navigation", () => ({ useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }) }));

const config = { state: "running", daily_target: 50, discovery_interval_minutes: 180, verify_interval_minutes: 1440, ai_daily_token_budget: 8000, updated_at: "" };

beforeEach(() => apiFetch.mockReset().mockResolvedValue({}));

describe("AgentControls", () => {
  it("disables pause when already paused and enables resume", () => {
    render(<AgentControls state="paused" />);
    expect(screen.getByRole("button", { name: "Pause" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Resume" })).toBeEnabled();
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
