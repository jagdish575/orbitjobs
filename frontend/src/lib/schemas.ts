import { z } from "zod";

// Messages are translation keys under `validation.*`; forms translate them.
export const emailField = z.string().trim().min(1, "required").pipe(z.email("emailInvalid"));
export const passwordField = z.string().min(10, "passwordTooShort").max(128, "passwordTooLong");

export const registerSchema = z.object({
  full_name: z.string().trim().min(1, "required").max(160, "tooLong"),
  email: emailField,
  password: passwordField,
  accept: z.literal(true, "acceptTerms"),
});
export type RegisterValues = z.infer<typeof registerSchema>;

export const loginSchema = z.object({ email: emailField, password: z.string().min(1, "required") });
export type LoginValues = z.infer<typeof loginSchema>;

export const forgotSchema = z.object({ email: emailField });

export const resetSchema = z
  .object({ password: passwordField, confirm: z.string() })
  .refine((v) => v.password === v.confirm, { message: "passwordsDiffer", path: ["confirm"] });

const optionalUrl = z
  .string()
  .trim()
  .max(500, "tooLong")
  .refine((v) => v === "" || /^https?:\/\/[^\s/]+\.[^\s]+$/i.test(v), "urlInvalid");

export const companySchema = z.object({
  company_name: z.string().trim().min(1, "required").max(200, "tooLong"),
  company_email: emailField,
  company_website: optionalUrl,
  industry: z.string().trim().max(120, "tooLong"),
  country: z.string(),
  city: z.string().trim().max(120, "tooLong"),
  recruiter_name: z.string().trim().min(1, "required").max(160, "tooLong"),
  recruiter_title: z.string().trim().max(160, "tooLong"),
  description: z.string().trim().max(5000, "tooLong"),
});
export type CompanyValues = z.infer<typeof companySchema>;

/** Empty strings become null so the API stores "not provided" rather than "". */
export function blankToNull<T extends Record<string, unknown>>(values: T): { [K in keyof T]: T[K] | null } {
  return Object.fromEntries(Object.entries(values).map(([k, v]) => [k, v === "" ? null : v])) as { [K in keyof T]: T[K] | null };
}
