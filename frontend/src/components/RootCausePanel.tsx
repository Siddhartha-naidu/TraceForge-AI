"use client";

import React from "react";
import { Crosshair, FileCode2 } from "lucide-react";
import { RootCauseCandidate } from "@/types/traceforge";

interface RootCausePanelProps {
  rootCauses: RootCauseCandidate[];
}

export function RootCausePanel({ rootCauses }: RootCausePanelProps) {
  if (!rootCauses.length) {
    return (
      <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 text-xs text-zinc-500">
        No root causes identified yet.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 shadow-lg">
      <div className="flex items-center gap-2 mb-4">
        <Crosshair className="w-4 h-4 text-rose-400" />
        <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
          Ranked Root Causes
        </h2>
      </div>

      <div className="space-y-3">
        {rootCauses.map((rc, idx) => {
          const pct = Math.round(rc.confidence * 100);
          return (
            <div
              key={`${rc.file_path}-${rc.function_name}-${idx}`}
              className="rounded-lg border border-zinc-800 bg-[#09090b] p-3.5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-2">
                  <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-zinc-800 text-[11px] font-bold text-zinc-200">
                    #{idx + 1}
                  </span>
                  <span className="inline-flex items-center gap-1.5 rounded bg-zinc-900 border border-zinc-800 px-2 py-0.5 text-xs font-mono text-indigo-300">
                    <FileCode2 className="w-3.5 h-3.5" />
                    {rc.file_path}:{rc.line_start}-{rc.line_end}
                  </span>
                  <span className="text-xs font-mono text-zinc-300">
                    {rc.function_name}()
                  </span>
                </div>

                <span className="text-xs font-mono font-semibold text-emerald-400">
                  {pct}% confidence
                </span>
              </div>

              {/* Confidence bar */}
              <div className="h-1.5 w-full rounded-full bg-zinc-800 overflow-hidden mb-2.5">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-emerald-400"
                  style={{ width: `${pct}%` }}
                />
              </div>

              <p className="text-xs text-zinc-300 leading-relaxed">
                {rc.explanation}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
