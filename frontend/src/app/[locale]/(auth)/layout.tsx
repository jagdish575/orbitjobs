import type { ReactNode } from "react";
import { Mark } from "@/components/brand";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="bg-mist">
      <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-lg flex-col justify-center px-4 py-14">
        <div className="rounded-[var(--radius-panel)] bg-white p-6 shadow-[var(--shadow-lift)] ring-1 ring-line sm:p-9">
          <Mark className="mb-6 size-9 text-navy" />
          {children}
        </div>
      </div>
    </div>
  );
}
