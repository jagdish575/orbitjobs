"use client";

import { useMemo, useState, type FormEvent } from "react";
import { encode } from "uqr";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";

type Props = {
  mode: "setup" | "verify";
  secret?: string;
  uri?: string;
  error: string | null;
  onSubmit: (code: string) => Promise<void>;
};

/** Groups a base32 key in fours so it can be typed into an authenticator app. */
export function groupKey(secret: string): string {
  return secret.replace(/(.{4})(?=.)/g, "$1 ");
}

export function MfaStep({ mode, secret, uri, error, onSubmit }: Props) {
  const [code, setCode] = useState("");
  const [invalid, setInvalid] = useState(false);
  const [busy, setBusy] = useState(false);
  // One square per dark module, drawn by React: nothing from the URI becomes markup.
  const qr = useMemo(() => (uri ? encode(uri, { border: 2 }) : null), [uri]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const clean = code.replace(/\s/g, "");
    if (!/^\d{6}$/.test(clean)) {
      setInvalid(true);
      return;
    }
    setInvalid(false);
    setBusy(true);
    try {
      await onSubmit(clean);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-5">
      <h1 className="text-2xl font-semibold tracking-[-0.02em]">
        {mode === "setup" ? "Set up your authenticator" : "Enter your code"}
      </h1>
      {mode === "setup" ? (
        <div className="space-y-4 text-sm text-muted">
          <p>
            Admin accounts need a second step. Scan this code with an authenticator app (for example
            Google Authenticator, Microsoft Authenticator or 1Password), then enter the 6 digits it shows.
          </p>
          {qr && (
            <svg
              role="img"
              aria-label="QR code for your authenticator app"
              viewBox={`0 0 ${qr.size} ${qr.size}`}
              shapeRendering="crispEdges"
              className="mx-auto size-48 rounded-md bg-white ring-1 ring-line"
            >
              <rect width={qr.size} height={qr.size} fill="white" />
              <path
                className="fill-navy"
                d={qr.data.flatMap((row, y) => row.map((dark, x) => (dark ? `M${x} ${y}h1v1h-1z` : ""))).join("")}
              />
            </svg>
          )}
          {secret && (
            <div>
              <p>Can&apos;t scan it? Enter this key instead:</p>
              <p className="mt-1 select-all rounded-md bg-mist px-3 py-2 font-mono text-[15px] tracking-wider text-ink" translate="no">
                {groupKey(secret)}
              </p>
            </div>
          )}
        </div>
      ) : (
        <p className="text-sm text-muted">Open your authenticator app and enter the 6-digit code for JobOrbit AI.</p>
      )}
      {error && <Alert>{error}</Alert>}
      <Field label="6-digit code" error={invalid ? "Enter the 6 digits from your authenticator app." : undefined}>
        {(id, d) => (
          <Input
            id={id}
            aria-describedby={d}
            aria-invalid={invalid}
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={7}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            className="font-mono tracking-[0.3em]"
            autoFocus
          />
        )}
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={busy}>
        {mode === "setup" ? "Turn on and sign in" : "Sign in"}
      </Button>
    </form>
  );
}
