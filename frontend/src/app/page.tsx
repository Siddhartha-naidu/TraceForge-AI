"use client";

import React, { useEffect, useState } from "react";
import { Terminal, Shield, Cpu, AlertCircle } from "lucide-react";
import { InteractiveBackground } from "@/components/InteractiveBackground";
import { InputPanel } from "@/components/InputPanel";
import { PipelineStepper } from "@/components/PipelineStepper";
import { SocraticCoachPanel } from "@/components/SocraticCoachPanel";
import { UserFixEditor } from "@/components/UserFixEditor";
import { DiffViewer } from "@/components/DiffViewer";
import { AstGraphView } from "@/components/AstGraphView";
import { RepairReport } from "@/components/RepairReport";
import {
  EditableFile,
  GuidedInvestigationReport,
  HealthStatus,
  SourceType,
  StageEvent,
  VerifyUserFixResponse,
} from "@/types/traceforge";

function resolveApiBaseUrl(): string {
  const envUrl =
    process.env.NEXT_PUBLIC_API_URL?.trim() ||
    process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  if (envUrl) {
    return envUrl;
  }
  if (
    typeof window !== "undefined" &&
    window.location.hostname !== "localhost" &&
    window.location.hostname !== "127.0.0.1"
  ) {
    return "https://traceforce-ai.onrender.com";
  }
  return "http://localhost:8000";
}

export default function HomePage() {
  const [sourceType, setSourceType] = useState<SourceType>("demo");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [bugReport, setBugReport] = useState("");

  const [apiBaseUrl, setApiBaseUrl] = useState<string>(
    () =>
      process.env.NEXT_PUBLIC_API_URL?.trim() ||
      process.env.NEXT_PUBLIC_API_BASE_URL?.trim() ||
      "http://localhost:8000"
  );
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [isVerifying, setIsVerifying] = useState(false);
  const [stages, setStages] = useState<StageEvent[]>([]);
  const [report, setReport] = useState<GuidedInvestigationReport | null>(null);
  const [verification, setVerification] =
    useState<VerifyUserFixResponse | null>(null);
  const [editedFiles, setEditedFiles] = useState<EditableFile[]>([]);
  const [activeFilePath, setActiveFilePath] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<
    "coach" | "report" | "diffs" | "ast"
  >("coach");

  useEffect(() => {
    const resolved = resolveApiBaseUrl();
    setApiBaseUrl(resolved);
    fetch(`${resolved}/api/health`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data: HealthStatus | null) => {
        if (data) setHealth(data);
      })
      .catch(() => {});
  }, []);

  const handleRunInvestigation = async () => {
    setIsRunning(true);
    setError(null);
    setReport(null);
    setVerification(null);
    setEditedFiles([]);
    setStages([]);

    try {
      const formData = new FormData();
      formData.append("source_type", sourceType);
      formData.append("bug_report", bugReport);
      if (sourceType === "github") {
        formData.append("github_url", githubUrl);
      }
      if (sourceType === "zip" && zipFile) {
        formData.append("zip_file", zipFile);
      }

      const res = await fetch(`${apiBaseUrl}/api/investigate/stream`, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Request failed (${res.status})`);
      }

      const reader = res.body?.getReader();
      if (!reader) {
        throw new Error("Streaming response body is unavailable.");
      }

      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const line = chunk.split("\n").find((l) => l.startsWith("data: "));
          if (!line) continue;

          const payload = JSON.parse(line.slice(6));
          if (payload.type === "stage") {
            const ev: StageEvent = payload.data;
            setStages((prev) => {
              const filtered = prev.filter((s) => s.stage !== ev.stage);
              return [...filtered, ev].sort((a, b) => a.stage - b.stage);
            });
          } else if (payload.type === "report") {
            const guided = payload.data as GuidedInvestigationReport;
            setReport(guided);
            setEditedFiles(guided.editable_files.map((f) => ({ ...f })));
            setActiveFilePath(guided.editable_files[0]?.file_path ?? "");
            setActiveTab("coach");
          } else if (payload.type === "error") {
            throw new Error(payload.data?.detail || "Pipeline error");
          }
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unknown error occurred.");
    } finally {
      setIsRunning(false);
    }
  };

  const handleUpdateFile = (filePath: string, newContent: string) => {
    setEditedFiles((prev) =>
      prev.map((f) =>
        f.file_path === filePath ? { ...f, content: newContent } : f
      )
    );
  };

  const handleResetFile = (filePath: string) => {
    const orig = report?.editable_files.find((f) => f.file_path === filePath);
    if (orig) {
      handleUpdateFile(filePath, orig.content);
    }
  };

  const handleVerifyUserFix = async () => {
    if (!report) return;
    setIsVerifying(true);
    setError(null);

    try {
      const res = await fetch(`${apiBaseUrl}/api/verify-user-fix`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          investigation_id: report.investigation_id,
          source_type: sourceType,
          github_url: sourceType === "github" ? githubUrl : null,
          edited_files: editedFiles,
          reproduction_test_filename: report.reproduction_test_filename,
          reproduction_test_code: report.reproduction_test_code,
          baseline_tests: report.baseline_tests,
        }),
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody.detail || `Verification failed (${res.status})`);
      }

      const data: VerifyUserFixResponse = await res.json();
      setVerification(data);
      setStages((prev) => {
        const filtered = prev.filter((s) => s.stage !== 5);
        return [
          ...filtered,
          {
            stage: 5,
            name: "User Fix & Sandbox Verification",
            status: data.verified ? ("completed" as const) : ("failed" as const),
            detail: data.verified
              ? `VERIFIED: ${data.after_tests.passed}/${data.after_tests.total} tests passed!`
              : `NEEDS WORK: ${data.after_tests.failed} failed, ${data.after_tests.errors} errors.`,
          },
        ].sort((a, b) => a.stage - b.stage);
      });
      setActiveTab("report");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to verify user fix."
      );
    } finally {
      setIsVerifying(false);
    }
  };

  const activeFileContent = editedFiles.find(
    (f) => f.file_path === activeFilePath
  )?.content;

  return (
    <div className="min-h-screen flex flex-col relative">
      <InteractiveBackground />

      {/* Top Navbar */}
      <header className="sticky top-0 z-20 border-b border-zinc-800 bg-[#09090b]/85 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600/20 border border-indigo-500/40">
              <Terminal className="w-4 h-4 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-zinc-100">
                TraceForge AI
              </h1>
              <p className="text-[11px] text-zinc-400">
                Don&apos;t just hand over the fix. Guide developers to discover and
                prove it themselves.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {health ? (
              <>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-[#111114] px-2.5 py-1 text-[11px] font-mono text-zinc-300">
                  <Cpu className="w-3.5 h-3.5 text-indigo-400" />
                  {health.active_runner_mode}
                </span>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-mono ${
                    health.gemini_configured
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                  }`}
                >
                  <Shield className="w-3.5 h-3.5" />
                  {health.gemini_configured ? health.model : "GEMINI_API_KEY missing"}
                </span>
              </>
            ) : (
              <span className="rounded-md border border-zinc-800 bg-[#111114] px-2.5 py-1 text-[11px] font-mono text-zinc-500">
                Backend: {apiBaseUrl}
              </span>
            )}
          </div>
        </div>
      </header>

      {/* Main Workbench */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-5 flex items-start gap-2.5 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs text-rose-200">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">Error: </span>
              {error}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Column: Input + Guided Stepper */}
          <div className="lg:col-span-5 space-y-6">
            <InputPanel
              sourceType={sourceType}
              setSourceType={setSourceType}
              githubUrl={githubUrl}
              setGithubUrl={setGithubUrl}
              zipFile={zipFile}
              setZipFile={setZipFile}
              bugReport={bugReport}
              setBugReport={setBugReport}
              isRunning={isRunning}
              onRun={handleRunInvestigation}
            />
            <PipelineStepper stages={stages} />
          </div>

          {/* Right Column: Socratic Coach + Interactive User Editor + Report */}
          <div className="lg:col-span-7 space-y-5">
            {report ? (
              <>
                <div className="flex flex-wrap items-center gap-1 rounded-lg border border-zinc-800 bg-[#111114]/95 p-1 w-fit">
                  {(
                    [
                      { id: "coach", label: "Socratic Coach & Editor" },
                      { id: "report", label: "Verification Report" },
                      {
                        id: "diffs",
                        label: `Your Diffs (${verification?.diffs.length ?? 0})`,
                      },
                      {
                        id: "ast",
                        label: `AST Graph (${report.ast_index.files.length})`,
                      },
                    ] as const
                  ).map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveTab(tab.id)}
                      className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                        activeTab === tab.id
                          ? "bg-zinc-800 text-white"
                          : "text-zinc-400 hover:text-zinc-200"
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                {activeTab === "coach" && (
                  <div className="space-y-5">
                    <SocraticCoachPanel
                      report={report}
                      bugReport={bugReport}
                      activeFileContent={activeFileContent}
                      apiBase={apiBaseUrl}
                    />
                    <UserFixEditor
                      files={editedFiles}
                      originalFiles={report.editable_files}
                      activeFilePath={activeFilePath}
                      setActiveFilePath={setActiveFilePath}
                      onUpdateFile={handleUpdateFile}
                      onResetFile={handleResetFile}
                      onVerifyFix={handleVerifyUserFix}
                      isVerifying={isVerifying}
                    />
                  </div>
                )}

                {activeTab === "report" && (
                  <RepairReport report={report} verification={verification} />
                )}

                {activeTab === "diffs" && (
                  <DiffViewer diffs={verification?.diffs ?? []} />
                )}

                {activeTab === "ast" && (
                  <AstGraphView astIndex={report.ast_index} />
                )}
              </>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-zinc-800 bg-[#111114]/60 p-12 text-center">
                <Terminal className="w-8 h-8 text-zinc-600 mb-3" />
                <h3 className="text-sm font-semibold text-zinc-300">
                  Ready for Socratic Guided Debugging
                </h3>
                <p className="mt-1.5 max-w-md text-xs text-zinc-500 leading-relaxed">
                  Choose <span className="text-zinc-300">4-Bug Demo</span> or{" "}
                  <span className="text-amber-300">Infinite Loop Bug</span>,
                  paste a GitHub URL, or upload a ZIP archive. TraceForge AI
                  will diagnose the bug, ask diagnostic questions, and let{" "}
                  <span className="text-emerald-400">you</span> write and verify
                  the fix in the sandbox.
                </p>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
