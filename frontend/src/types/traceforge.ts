export type SourceType = "demo" | "github" | "zip";

export type RunnerMode = "docker-isolated" | "subprocess-restricted-fallback";

export interface TestCaseResult {
  nodeid: string;
  outcome: "passed" | "failed" | "error" | "skipped";
  duration: number;
  traceback?: string | null;
}

export interface TestRunSummary {
  passed: number;
  failed: number;
  errors: number;
  skipped: number;
  total: number;
  duration_seconds: number;
  runner_mode: RunnerMode;
  timed_out: boolean;
  raw_output: string;
  failures: TestCaseResult[];
}

export interface ASTSymbol {
  name: string;
  kind: "function" | "class" | "method";
  file_path: string;
  start_line: number;
  end_line: number;
  calls: string[];
  docstring?: string | null;
}

export interface ASTFileNode {
  file_path: string;
  imports: string[];
  symbols: ASTSymbol[];
  line_count: number;
}

export interface ASTIndex {
  files: ASTFileNode[];
  call_edges: Array<{ source: string; target: string }>;
}

export interface RootCauseCandidate {
  file_path: string;
  function_name: string;
  line_start: number;
  line_end: number;
  confidence: number;
  explanation: string;
}

export interface FileDiff {
  file_path: string;
  unified_diff: string;
  additions: number;
  deletions: number;
}

export interface StageEvent {
  stage: number;
  name: string;
  status: "pending" | "running" | "completed" | "failed";
  detail: string;
}

export interface InvestigationReport {
  investigation_id: string;
  status: "VERIFIED" | "FAILED" | "UNVERIFIED";
  runner_mode: RunnerMode;
  baseline_tests: TestRunSummary;
  repro_test_verified: boolean;
  after_tests: TestRunSummary;
  regression_free: boolean;
  retry_count: number;
  root_causes: RootCauseCandidate[];
  reproduction_test_filename: string;
  reproduction_test_code: string;
  diffs: FileDiff[];
  ast_index: ASTIndex;
  known_limitations: string[];
  summary: string;
  stages: StageEvent[];
  created_at: string;
}

export interface HealthStatus {
  status: string;
  docker_available: boolean;
  active_runner_mode: RunnerMode;
  gemini_configured: boolean;
  model: string;
}
