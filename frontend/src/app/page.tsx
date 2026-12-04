"use client";

import React, { useEffect, useState } from "react";
import { Terminal, Shield, Cpu, AlertCircle } from "lucide-react";
import { InputPanel } from "@/components/InputPanel";
import { PipelineStepper } from "@/components/PipelineStepper";
import { RootCausePanel } from "@/components/RootCausePanel";
import { DiffViewer } from "@/components/DiffViewer";
import { AstGraphView } from "@/components/AstGraphView";
import { RepairReport } from "@/components/RepairReport";
import {
  HealthStatus,
  InvestigationReport,
  SourceType,
  StageEvent,
} from "@/types/traceforge";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";

export default function HomePage() {
  const [sourceType, setSourceType] = useState<SourceType>("demo");
  const [githubUrl, setGithubUrl] = useState("");
  const [zipFile, setZipFile] = useState<File | null>(null);
  const [bugReport, setBugReport] = useState("");

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [isRunning, setIsRunning] = useState(false);
  const [stages, setStages] = useState<StageEvent[]>([]);
  const [report, setReport] = useState<InvestigationReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<"report" | "diffs" | "ast">("report");

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data: HealthStatus | null) => {
        if (data) setHealth(data);
      })
      .catch(() => {
        // Backend may not be running yet
      });
  }, []);

  const handleRunInvestigation = async () => {
    setIsRunning(true);
    setError(null);
    setReport(null);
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

      const res = await fetch(`${API_BASE}/api/investigate/stream`, {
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
          const line = chunk
            .split("\n")
            .find((l) => l.startsWith("data: "));
          if (!line) continue;

          const payload = JSON.parse(line.slice(6));
          if (payload.type === "stage") {
            const ev: StageEvent = payload.data;
            setStages((prev) => {
              const filtered = prev.filter((s) => s.stage !== ev.stage);
              return [...filtered, ev].sort((a, b) => a.stage - b.stage);
            });
          } else if (payload.type === "report") {
            setReport(payload.data as InvestigationReport);
            setActiveTab("report");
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

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 border-b border-zinc-800 bg-[#09090b]/90 backdrop-blur">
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
                Don&apos;t just fix the bug. Prove why it was broken.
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
                Backend: {API_BASE}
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
              <span className="font-semibold">Investigation Error: </span>
              {error}
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left Column: Input + 7-Stage Stepper */}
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

          {/* Right Column: Investigation Results */}
          <div className="lg:col-span-7 space-y-5">
            {report ? (
              <>
                <div className="flex items-center gap-1 rounded-lg border border-zinc-800 bg-[#111114] p-1 w-fit">
                  {(
                    [
                      { id: "report", label: "Repair Report & Root Causes" },
                      { id: "diffs", label: `Unified Diffs (${report.diffs.length})` },
                      { id: "ast", label: `AST Graph (${report.ast_index.files.length})` },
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

                {activeTab === "report" && (
                  <div className="space-y-5">
                    <RepairReport report={report} />
                    <RootCausePanel rootCauses={report.root_causes} />
                  </div>
                )}

                {activeTab === "diffs" && <DiffViewer diffs={report.diffs} />}

                {activeTab === "ast" && (
                  <AstGraphView astIndex={report.ast_index} />
                )}
              </>
            ) : (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-zinc-800 bg-[#111114]/50 p-12 text-center">
                <Terminal className="w-8 h-8 text-zinc-600 mb-3" />
                <h3 className="text-sm font-semibold text-zinc-300">
                  Ready for Autonomous Investigation
                </h3>
                <p className="mt-1.5 max-w-md text-xs text-zinc-500 leading-relaxed">
                  Select the <span className="text-zinc-300">1-Click Demo Preset</span>,
                  paste a public GitHub URL, or upload a Python ZIP archive to run
                  AST indexing, baseline pytest execution, root-cause ranking,
                  reproduction testing, and verified code repair.
                </p>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
