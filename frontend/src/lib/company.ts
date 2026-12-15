import type { CompanyValues } from "./schemas";

export type EmployerProfile = {
  recruiter_name: string;
  recruiter_title: string | null;
  company_email: string;
  email_domain_matches: boolean;
  company: { name: string; slug: string; website: string | null; industry: string | null; country: string | null; city: string | null; description: string | null; logo_url: string | null; verification_status: string };
};

export function toCompanyValues(p: EmployerProfile | null, fallbackName = "", fallbackEmail = ""): CompanyValues {
  return {
    company_name: p?.company.name ?? "",
    company_email: p?.company_email ?? fallbackEmail,
    company_website: p?.company.website ?? "",
    industry: p?.company.industry ?? "",
    country: p?.company.country ?? "",
    city: p?.company.city ?? "",
    recruiter_name: p?.recruiter_name ?? fallbackName,
    recruiter_title: p?.recruiter_title ?? "",
    description: p?.company.description ?? "",
  };
}
