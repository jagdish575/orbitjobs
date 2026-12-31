import { SourceTable } from "@/components/admin/source-table";
import { PageTitle } from "@/components/admin/ui";
import { EmptyState } from "@/components/ui/misc";
import { Link } from "@/i18n/navigation";
import type { Source } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

export default async function SourcesPage({ searchParams }: { searchParams: Promise<{ enabled?: string; page?: string }> }) {
  const { enabled, page } = await searchParams;
  const qs = new URLSearchParams({ page_size: "200", page: String(Math.max(1, Number(page) || 1)) });
  if (enabled === "true" || enabled === "false") qs.set("enabled", enabled);
  const data = await serverApi<{ items: Source[]; total: number }>(`/admin/sources?${qs}`);
  const tab = (value: string | undefined, label: string) => (
    <Link href={value ? `/admin/agents/sources?enabled=${value}` : "/admin/agents/sources"} aria-current={enabled === value ? "page" : undefined}
      className="rounded-full px-3 py-1 text-sm ring-1 ring-line aria-[current=page]:bg-navy aria-[current=page]:text-white">{label}</Link>
  );
  return (
    <>
      <PageTitle sub="Only enable a source after reading its terms. Sources flagged 'needs attribution' require a followed backlink on every listing.">Sources ({data.total})</PageTitle>
      <div className="mb-4 flex gap-2">{tab(undefined, "All")}{tab("true", "Enabled")}{tab("false", "Disabled")}</div>
      {data.items.length === 0
        ? <EmptyState title="No sources" body="Load the starter list with: python -m app.cli seed-sources" />
        : <SourceTable sources={data.items} />}
    </>
  );
}
