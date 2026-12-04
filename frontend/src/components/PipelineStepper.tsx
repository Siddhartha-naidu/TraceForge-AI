"use client";

import React from "react";
import { CheckCircle2, Circle, Loader2, XCircle } from "lucide-react";
import { StageEvent } from "@/types/traceforge";

const DEFAULT_STAGES: StageEvent[] = [
  { stage: 1, name: "Workspace Ingestion", status: "pending", detail: "Waiting to start" },
  { stage: 2, name: "AST Codebase Intelligence", status: "pending", detail: "Parse Python AST & call graph" },
  { stage: 3, name: "Baseline Test Execution", status: "pending", detail: "Establish initial pytest baseline" },
  { stage: 4, name: "AI Root Cause & Patch Generation", status: "pending", detail: "Rank root causes & craft patch" },
  { stage: 5, name: "Patch Application & Unified Diff", status: "pending", detail: "Apply surgical edits & compute diffs" },
  { stage: 6, name: "Executable Verification", status: "pending", detail: "Verify zero regressions (up to 2 retries)" },
  { stage: 7, name: "Explainable Repair Report", status: "pending", detail: "Assemble proof & limitations" },
];

interface PipelineStepperProps {
  stages: StageEvent[];
}

export function PipelineStepper({ stages }: PipelineStepperProps) {
  const merged = DEFAULT_STAGES.map((def) => {
    const live = stages.find((s) => s.stage === def.stage);
    return live ?? def;
  });

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 shadow-lg">
      <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase mb-4">
        7-Stage Verification Pipeline
      </h2>
      <div className="space-y-3">
        {merged.map((st) => {
          const icon =
            st.status === "completed" ? (
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            ) : st.status === "running" ? (
              <Loader2 className="w-4 h-4 text-indigo-400 animate-spin shrink-0" />
            ) : st.status === "failed" ? (
              <XCircle className="w-4 h-4 text-rose-400 shrink-0" />
            ) : (
              <Circle className="w-4 h-4 text-zinc-600 shrink-0" />
            );

          return (
            <div
              key={st.stage}
              className={`flex items-start gap-3 rounded-lg border px-3 py-2.5 transition ${
                st.status === "running"
                  ? "border-indigo-500/40 bg-indigo-500/5"
                  : st.status === "completed"
                  ? "border-emerald-500/20 bg-emerald-500/5"
                  : st.status === "failed"
                  ? "border-rose-500/30 bg-rose-500/5"
                  : "border-zinc-800/70 bg-[#09090b]/60"
              }`}
            >
              <div className="mt-0.5">{icon}</div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-zinc-200">
                    {st.stage}. {st.name}
                  </span>
                  <span className="text-[10px] font-mono uppercase tracking-wider text-zinc-500">
                    {st.status}
                  </span>
                </div>
                {st.detail && (
                  <p className="mt-0.5 text-xs text-zinc-400 break-words">
                    {st.detail}
                  </p>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
