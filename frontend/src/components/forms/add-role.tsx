"use client";

import { useRouter } from "@/i18n/navigation";
import { apiFetch } from "@/lib/api";

export function AddRoleButton({ role, label }: { role: "candidate" | "employer"; label: string }) {
  const router = useRouter();
  return (
    <button
      type="button"
      onClick={async () => {
        await apiFetch("/me/roles", { json: { role } });
        router.refresh();
      }}
      className="text-sm font-medium text-electric hover:underline"
    >
      {label}
    </button>
  );
}
