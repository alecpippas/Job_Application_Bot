/** Types derived from docs/contracts/api/API_CONTRACTS.md and EVENT_SCHEMAS.md (envelope + resources). */

export type ApiMeta = {
  request_id: string;
  timestamp: string;
};

export type ApiEnvelope<T> = {
  data: T | null;
  error: ApiErrorBody | null;
  meta: ApiMeta;
};

export type ApiErrorBody = {
  code: string;
  message: string;
  details?: unknown;
};

export type FieldError = {
  field_path: string;
  code: string;
  message: string;
  constraint?: string;
};

export type ValidationDetails = {
  field_errors?: FieldError[];
  invalid_fields?: string[];
};

export type Paginated<T> = {
  items: T[];
  next_cursor: string | null;
  has_more: boolean;
};

export type Profile = {
  id: string;
  full_name: string;
  email: string;
  phone: string;
  location: { city: string; region: string; country: string };
  linkedin_url: string;
  portfolio_url: string;
  work_authorization: string;
  requires_sponsorship: boolean;
  created_at: string;
  updated_at: string;
};

export type JobPreference = {
  id: string;
  profile_id: string;
  preferred_titles: string[];
  preferred_locations: string[];
  remote_preference: string;
  employment_types: string[];
  salary_min: number | null;
  salary_currency: string | null;
  include_keywords: string[];
  exclude_keywords: string[];
  updated_at: string;
};

export type ResumeVersionSummary = {
  id: string;
  version_number: number;
  file_name: string;
  mime_type: string;
  file_size_bytes: number;
  created_at: string;
};

export type Resume = {
  id: string;
  name: string;
  is_default: boolean;
  latest_version: ResumeVersionSummary | null;
  status: string;
  updated_at: string;
};

export type JobRankingSummary = {
  score: number;
  rank: number;
  signals: {
    title?: number;
    semantic?: number;
    location?: number;
    recency?: number;
    penalty?: number;
  };
  explanation_ref?: string | null;
};

export type Job = {
  id: string;
  title: string;
  company_name: string;
  location_text: string;
  is_remote: boolean;
  canonical_url: string;
  status: string;
  ranking: JobRankingSummary | null;
  posted_at: string | null;
  discovered_at: string;
};

export type DiscoveryRun = {
  id: string;
  status: string;
  phase: string;
  sub_phase: string | null;
  resolution_strategy: string | null;
  intent_summary: Record<string, unknown> | null;
  companies_targeted: number;
  companies_resolved: number;
  boards_resolved: number;
  companies_failed: number;
  robots_denied_count: number;
  source_count: number;
  jobs_seen: number;
  jobs_created: number;
  jobs_updated: number;
  error_code: string | null;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
};

export type Application = {
  id: string;
  job_id: string;
  profile_id: string;
  selected_resume_version_id: string | null;
  status: string;
  queued_at: string;
  submitted_at: string | null;
  last_run_id: string | null;
  submission_artifact_ref: string | null;
  updated_at: string;
  latest_run?: { id: string; status: string; updated_at: string } | null;
};

export type ApplicationRun = {
  id: string;
  application_id: string;
  job_id: string;
  profile_id: string;
  resume_version_id: string;
  status: string;
  pause_reason: string | null;
  failure_code: string | null;
  current_step_id: string | null;
  profile_snapshot_ref: string;
  last_checkpoint_at: string | null;
  portal_session_id: string | null;
  submission_artifact_id: string | null;
  started_at: string | null;
  ended_at: string | null;
  updated_at: string;
};

export type ManualTask = {
  id: string;
  run_id: string;
  application_id: string;
  task_type: string;
  reason_code: string;
  status: string;
  instructions: string;
  context_ref: string | null;
  created_at: string;
  resolved_at: string | null;
  updated_at: string;
};

export type RunEventProjection = {
  schema_version: number;
  event_id: string;
  event_name: string;
  occurred_at: string;
  run_id: string;
  step_id?: string | null;
  severity: string;
  producer: string;
  error_code?: string | null;
  artifact_ids?: string[] | null;
  application_id?: string | null;
  job_id?: string | null;
  payload: Record<string, unknown>;
};

export type ArtifactMeta = {
  artifact_id: string;
  content_type: string;
  size_bytes: number;
  download_url: string;
};

export type AnswerBankEntry = {
  id: string;
  question_key: string;
  question_text: string;
  answer_text: string;
  answer_format: string | null;
  source: string | null;
  confidence: number | null;
  status: string;
  updated_at: string;
};

export type CoverLetter = {
  id: string;
  title: string;
  body_markdown: string;
  target_role_hint: string | null;
  target_company_hint: string | null;
  status: string;
  updated_at: string;
};

export type PortalAccountMeta = {
  id: string;
  portal_key: string;
  account_label: string;
  login_identifier_hint: string;
  session_status: string;
  last_validated_at: string | null;
  session_artifact_ref: string | null;
};

export type DiscoveryIntent = {
  mode: "full" | "incremental";
  resolution_strategy: "hybrid" | "search_only" | "static_seeds_only";
  target_companies?: { name?: string; domain?: string; careers_url_hint?: string }[];
  keywords?: string[];
  locations?: string[];
  remote_preference?: "any" | "remote" | "onsite";
  max_companies?: number;
  max_jobs_per_board?: number;
  max_jobs_total?: number;
  allow_domains?: string[];
  deny_domains?: string[];
};
