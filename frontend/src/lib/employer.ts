export type EmployerJob = {
  id: string;
  slug: string;
  title: string;
  status: string;
  review_reason: string | null;
  description: string | null;
  location_text: string | null;
  country: string | null;
  city: string | null;
  workplace_type: string | null;
  employment_type: string | null;
  experience_min: number | null;
  experience_max: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  application_url: string | null;
  category: string | null;
  skills: string[];
  created_at: string;
  published_at: string | null;
  expires_at: string | null;
};

export type EmployerStats = {
  days: number;
  totals: { views: number; saves: number; apply_clicks: number };
  jobs: { id: string; slug: string; title: string; status: string; published_at: string | null; views: number; saves: number; apply_clicks: number }[];
  series: { day: string; views: number; apply_clicks: number }[];
};

export type HistoryItem = { id: string; slug: string; title: string; status: string; published_at: string | null; closed_at: string };

export type Team = {
  is_owner: boolean;
  members: { user_id: string; name: string; email: string; title: string | null; is_owner: boolean }[];
  invites: { id: string; email: string; expires_at: string; created_at: string }[];
};

export const LIVE = ["active", "verified"];
