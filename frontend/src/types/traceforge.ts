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

export interface SuspectedLocation {
  file_path: string;
  function_name: string;
  line_range: string;
  focus_area: string;
  confidence: number;
}

export interface RootCauseCandidate {
  file_path: string;
  function_name: string;
  line_start: number;
  line_end: number;
  confidence: number;
  explanation: string;
}

export interface SocraticQuestion {
  id: number;
  question: string;
  target_file: string;
  hint_focus: string;
}

export interface ProgressiveHint {
  level: 1 | 2 | 3;
  title: string;
  hint: string;
}

export interface EditableFile {
  file_path: string;
  content: string;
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

export interface GuidedInvestigationReport {
  investigation_id: string;
  status: "GUIDED_READY" | "FAILED";
  runner_mode: RunnerMode;
  baseline_tests: TestRunSummary;
  repro_test_verified: boolean;
  issue_explanation: string;
  suspected_locations: SuspectedLocation[];
  socratic_questions: SocraticQuestion[];
  progressive_hints: ProgressiveHint[];
  reproduction_test_filename: string;
  reproduction_test_code: string;
  editable_files: EditableFile[];
  ast_index: ASTIndex;
  known_limitations: string[];
  stages: StageEvent[];
  created_at: string;
}

export interface VerifyUserFixResponse {
  investigation_id: string;
  verified: boolean;
  status: "VERIFIED" | "NEEDS_WORK";
  runner_mode: RunnerMode;
  before_tests: TestRunSummary;
  after_tests: TestRunSummary;
  regression_free: boolean;
  repro_test_passed: boolean;
  diffs: FileDiff[];
  failing_feedback?: string | null;
}

export interface MentorChatResponse {
  guidance: string;
}

export interface HealthStatus {
  status: string;
  docker_available: boolean;
  active_runner_mode: RunnerMode;
  gemini_configured: boolean;
  model: string;
}
