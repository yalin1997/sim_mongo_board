export type Job = Record<string, unknown> & {
  job_id: string;
  _version: number;
};

export interface JobListResponse {
  items: Job[];
  page: number;
  page_size: number;
  total: number;
  estimated: boolean;
}

export interface SchemaResponse {
  keys: string[];
  sample_size: number;
}

export interface AuditEntry {
  job_id: string;
  actor: string;
  action: string;
  changed_keys: string[];
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  ts: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    request_id: string;
  };
}
