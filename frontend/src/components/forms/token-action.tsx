"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { apiFetch } from "@/lib/api";

type State = "working" | "ok" | "failed";

/** POSTs ?token= to an endpoint once on mount and renders by outcome. */
export function TokenAction({ endpoint, children }: { endpoint: string; children: (state: State) => ReactNode }) {
  const token = useSearchParams().get("token");
  const [state, setState] = useState<State>(token ? "working" : "failed");
  const sent = useRef(false);

  useEffect(() => {
    if (!token || sent.current) return;
    sent.current = true;
    apiFetch(endpoint, { json: { token } }).then(
      () => setState("ok"),
      () => setState("failed"),
    );
  }, [endpoint, token]);

  return <>{children(state)}</>;
}
