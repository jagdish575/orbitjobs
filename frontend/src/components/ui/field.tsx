import { clsx } from "clsx";
import { forwardRef, useId, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";

export const controlClass = clsx(
  "block w-full rounded-[var(--radius-control)] bg-white px-3.5 text-[15px] text-ink",
  "ring-1 ring-inset ring-line placeholder:text-subtle",
  "focus:outline-none focus:ring-2 focus:ring-electric",
  "aria-[invalid=true]:ring-danger disabled:bg-mist",
);

type FieldProps = { label: ReactNode; error?: string; hint?: ReactNode; optional?: string; children: (id: string, describedBy?: string) => ReactNode };

export function Field({ label, error, hint, optional, children }: FieldProps) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="flex items-baseline justify-between text-sm font-medium text-ink">
        {label}
        {optional && <span className="text-xs font-normal text-subtle">{optional}</span>}
      </label>
      {children(id, [hintId, errorId].filter(Boolean).join(" ") || undefined)}
      {hint && !error && <p id={hintId} className="text-xs text-subtle">{hint}</p>}
      {error && <p id={errorId} className="text-sm text-danger">{error}</p>}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...rest }, ref) {
  return <input ref={ref} className={clsx(controlClass, "h-11", className)} {...rest} />;
});

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, ...rest }, ref) {
  return <select ref={ref} className={clsx(controlClass, "h-11 pe-9", className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...rest }, ref) {
  return <textarea ref={ref} className={clsx(controlClass, "min-h-28 py-2.5", className)} {...rest} />;
});
