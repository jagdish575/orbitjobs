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

export type ExperienceEntry = { title: string; company: string; location: string; start: string; end: string; current: boolean; description: string };
export type EducationEntry = { institution: string; degree: string; field: string; start_year: string; end_year: string };
export type CertificationEntry = { name: string; issuer: string; year: string; url: string };

export type CandidateProfile = {
  full_name: string;
  email: string;
  photo_url: string | null;
  completion_percent: number;
  headline: string | null;
  phone: string | null;
  country: string | null;
  city: string | null;
  current_title: string | null;
  years_experience: number | null;
  summary: string | null;
  experience: Partial<Record<keyof ExperienceEntry, string | boolean | null>>[];
  education: Partial<Record<keyof EducationEntry, string | number | null>>[];
  certifications: Partial<Record<keyof CertificationEntry, string | number | null>>[];
  projects: { name?: string | null; description?: string | null; url?: string | null }[];
  skills: string[];
  portfolio_url: string | null;
  linkedin_url: string | null;
  github_url: string | null;
  preferred_titles: string[];
  preferred_industries: string[];
  preferred_countries: string[];
  preferred_salary_min: number | null;
  preferred_salary_currency: string | null;
  preferred_salary_period: string | null;
  employment_types: string[];
  workplace_types: string[];
  availability: string | null;
};
