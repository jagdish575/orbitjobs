import { AgentControls } from "@/components/admin/agent-controls";
import { SettingsForm } from "@/components/admin/settings-form";
import { PageTitle, Panel, Tiles } from "@/components/admin/ui";
import type { AgentConfig, AgentHealth } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

export default async function AgentsPage() {
  const { config, health } = await serverApi<{ config: AgentConfig; health: AgentHealth }>("/admin/agent");
  return (
    <>
      <PageTitle sub="Pause and stop take effect at the next record; nothing is cut off half-written.">Discovery agent</PageTitle>
      <div className="space-y-6">
        <Tiles items={[
          ["State", config.state],
          ["Published today", `${health.target_progress.published_today} / ${health.target_progress.target}`],
          ["Ready to publish", health.records.ready ?? 0],
          ["Failed records", health.records.failed ?? 0],
        ]} />
        <Panel title="Controls"><AgentControls state={config.state} /></Panel>
        <Panel title="Settings"><SettingsForm config={config} /></Panel>
      </div>
    </>
  );
}
