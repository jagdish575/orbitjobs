export type Me = {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
  email_verified: boolean;
  preferred_locale: string;
  onboarding_complete: boolean;
};

export type Salary = { min: number | null; max: number | null; currency: string | null; period: string | null };

export type JobCard = {
  slug: string;
  title: string;
  company: { name: string; slug: string; logo_url: string | null };
  location_text: string | null;
  country: string | null;
  workplace_type: "onsite" | "hybrid" | "remote" | null;
  employment_type: "full_time" | "part_time" | "contract" | "internship" | "temporary" | null;
  salary: Salary | null;
  posted_at: string | null;
  skills: string[];
};

export type JobDetail = JobCard & {
  id: string;
  description: string | null;
  description_lang: string | null;
  experience_min: number | null;
  experience_max: number | null;
  seniority: string | null;
  category: string | null;
  source_domain: string | null;
  application_domain: string | null;
  first_discovered_at: string;
  last_verified_at: string | null;
  status: "active" | "verified" | "expired" | "closed";
};

export type Page<T> = { items: T[]; total: number; page: number; page_size: number };

export type CompanyCard = {
  name: string;
  slug: string;
  logo_url: string | null;
  industry: string | null;
  country: string | null;
  city: string | null;
  verification_status: string;
  active_jobs: number;
};

export type CompanyDetail = { company: CompanyCard; website: string | null; description: string | null; jobs: JobCard[] };
export type Category = { slug: string; name_key: string; active_jobs: number };
export type Stats = { active_jobs: number; companies: number; countries: number; jobs_added_7d: number };
