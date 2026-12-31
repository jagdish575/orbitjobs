import { PageTitle, Panel, Tiles } from "@/components/admin/ui";
import { Badge } from "@/components/ui/misc";
import type { AiStatus } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

const EXPLAIN: Record<string, string> = {
  not_configured: "No EURI_API_KEY is set. The engine runs on rules only.",
  auth_failed: "EURI rejected the key (401). Create a new key at euron.one/euri, update EURI_API_KEY and restart the workers.",
  quota_exhausted: "EURI reported the daily quota or wallet is exhausted (403). AI calls resume tomorrow (UTC).",
  budget_reached: "Today's token budget is used up. Raise it on the agent page or wait until tomorrow (UTC).",
  idle: "Configured, but no calls yet today.",
  ok: "The last call succeeded.",
  degraded: "Recent calls failed (rate limits, timeouts or invalid output). Records keep flowing on rules.",
};

export default async function AiPage() {
  const ai = await serverApi<AiStatus>("/admin/ai");
  const tone = ai.status === "ok" || ai.status === "idle" ? "success" : ai.status === "not_configured" ? "neutral" : "danger";
  return (
    <>
      <PageTitle sub={`${ai.base_url} · model ${ai.model} · embeddings ${ai.embed_model} · key ${ai.api_key}`}>AI provider (EURI)</PageTitle>
      <div className="space-y-6">
        <Panel title="Status"><p className="text-sm"><Badge tone={tone}>{ai.status.replaceAll("_", " ")}</Badge> <span className="ms-2 text-muted">{EXPLAIN[ai.status] ?? ""}</span></p></Panel>
        <Tiles items={[
          ["Requests today", ai.today.requests], ["Tokens today", `${ai.today.tokens} / ${ai.today.token_budget}`],
          ["Estimated cost", `$${ai.today.cost_usd.toFixed(4)}`], ["Errors today", ai.today.errors],
          ["Rate limited", ai.today.rate_limited], ["Latency p50", ai.today.latency_p50_ms === null ? "—" : `${ai.today.latency_p50_ms} ms`],
          ["Latency p95", ai.today.latency_p95_ms === null ? "—" : `${ai.today.latency_p95_ms} ms`],
        ]} />
        <Panel title="Calls by outcome (today)">
          <ul className="text-sm">{Object.entries(ai.by_status).map(([k, v]) => <li key={k} className="flex justify-between border-b border-line py-1"><span>{k}</span><span className="tabular">{v}</span></li>)}</ul>
        </Panel>
      </div>
    </>
  );
}
