"use client";

import { useState, type FormEvent } from "react";
import { PasswordInput } from "@/components/forms/password-input";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/field";
import { Alert } from "@/components/ui/misc";
import { useRouter } from "@/i18n/navigation";
import { ApiError, apiFetch } from "@/lib/api";
import { MfaStep } from "./mfa-step";

type Step = { kind: "password" } | { kind: "setup"; secret: string; uri: string } | { kind: "verify" };
type Started = { mfa: "setup"; secret: string; uri: string } | { mfa: "required" };

const MESSAGES: Record<string, string> = {
  invalid_credentials: "Incorrect email or password.",
  too_many_attempts: "Too many attempts. Wait 15 minutes and try again.",
  rate_limited: "Too many attempts. Wait a few minutes and try again.",
  invalid_code: "That code is not valid. Try the current one from your app.",
  sign_in_expired: "Your sign-in timed out. Enter your password again.",
  unavailable: "Sign-in is temporarily unavailable. Try again shortly.",
};

function message(error: unknown): string {
  if (error instanceof ApiError) return MESSAGES[error.code] ?? (error.status === 429 ? MESSAGES.rate_limited : "Something went wrong. Try again.");
  return "Something went wrong. Try again.";
}

/** Admin sign-in: password, then an authenticator code (set up on the first sign-in). */
export function AdminLogin() {
  const router = useRouter();
  const [step, setStep] = useState<Step>({ kind: "password" });
  const [error, setError] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  async function start(event: FormEvent) {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const started = await apiFetch<Started>("/admin/auth/login", { json: { email: email.trim(), password } });
      setPassword("");
      setStep(started.mfa === "setup" ? { kind: "setup", secret: started.secret, uri: started.uri } : { kind: "verify" });
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  }

  async function finish(code: string) {
    setError(null);
    try {
      await apiFetch(step.kind === "setup" ? "/admin/auth/mfa/setup" : "/admin/auth/mfa", { json: { code } });
      router.replace("/admin");
      router.refresh();
    } catch (err) {
      if (err instanceof ApiError && err.code === "sign_in_expired") setStep({ kind: "password" });
      setError(message(err));
    }
  }

  if (step.kind !== "password") {
    return <MfaStep mode={step.kind} secret={step.kind === "setup" ? step.secret : undefined} uri={step.kind === "setup" ? step.uri : undefined} error={error} onSubmit={finish} />;
  }

  return (
    <form onSubmit={start} noValidate className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-[-0.02em]">Admin sign-in</h1>
        <p className="mt-1 text-sm text-muted">For JobOrbit AI staff. You&apos;ll need your authenticator app.</p>
      </div>
      {error && <Alert>{error}</Alert>}
      <Field label="Email">
        {(id) => <Input id={id} type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />}
      </Field>
      <Field label="Password">
        {(id) => <PasswordInput id={id} autoComplete="current-password" toggleLabel="Show password" value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={busy}>Continue</Button>
    </form>
  );
}
