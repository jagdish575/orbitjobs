import { SystemCards } from "@/components/admin/system-cards";
import { PageTitle } from "@/components/admin/ui";
import type { SystemStatus } from "@/lib/admin";
import { serverApi } from "@/lib/server-api";

export default async function AdminSystemPage() {
  const status = await serverApi<SystemStatus>("/admin/system");
  return (
    <>
      <PageTitle sub="Checked when this page loads. Reload to check again.">System</PageTitle>
      <SystemCards status={status} />
    </>
  );
}
