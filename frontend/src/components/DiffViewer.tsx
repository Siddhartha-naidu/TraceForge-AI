"use client";

import React, { useState } from "react";
import { Check, Copy, FileDiff as FileDiffIcon } from "lucide-react";
import { FileDiff } from "@/types/traceforge";

interface DiffViewerProps {
  diffs: FileDiff[];
}

export function DiffViewer({ diffs }: DiffViewerProps) {
  const [copiedFile, setCopiedFile] = useState<string | null>(null);

  const handleCopy = async (filePath: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedFile(filePath);
    setTimeout(() => setCopiedFile(null), 1800);
  };

  if (!diffs.length) {
    return (
      <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 text-xs text-zinc-500">
        No file diffs generated.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 shadow-lg space-y-4">
      <div className="flex items-center gap-2">
        <FileDiffIcon className="w-4 h-4 text-emerald-400" />
        <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
          Verified Unified Diffs
        </h2>
      </div>

      {diffs.map((diff) => {
        const lines = diff.unified_diff.split("\n");
        const isCopied = copiedFile === diff.file_path;

        return (
          <div
            key={diff.file_path}
            className="rounded-lg border border-zinc-800 bg-[#09090b] overflow-hidden"
          >
            <div className="flex items-center justify-between border-b border-zinc-800 bg-zinc-900/60 px-3.5 py-2">
              <div className="flex items-center gap-3">
                <span className="font-mono text-xs text-zinc-200">
                  {diff.file_path}
                </span>
                <span className="text-[11px] font-mono text-emerald-400">
                  +{diff.additions}
                </span>
                <span className="text-[11px] font-mono text-rose-400">
                  -{diff.deletions}
                </span>
              </div>

              <button
                type="button"
                onClick={() => handleCopy(diff.file_path, diff.unified_diff)}
                className="inline-flex items-center gap-1 rounded border border-zinc-700 bg-zinc-800/80 px-2 py-1 text-[11px] text-zinc-300 hover:bg-zinc-700 transition"
              >
                {isCopied ? (
                  <>
                    <Check className="w-3 h-3 text-emerald-400" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="w-3 h-3" />
                    Copy Diff
                  </>
                )}
              </button>
            </div>

            <pre className="overflow-x-auto p-3 text-xs font-mono leading-5">
              {lines.map((line, i) => {
                let rowClass = "text-zinc-400";
                if (line.startsWith("+") && !line.startsWith("+++")) {
                  rowClass = "bg-emerald-500/15 text-emerald-300";
                } else if (line.startsWith("-") && !line.startsWith("---")) {
                  rowClass = "bg-rose-500/15 text-rose-300";
                } else if (line.startsWith("@@")) {
                  rowClass = "text-indigo-400 bg-indigo-500/10";
                } else if (line.startsWith("---") || line.startsWith("+++")) {
                  rowClass = "text-zinc-500 font-semibold";
                }
                return (
                  <div key={i} className={`px-2 -mx-2 ${rowClass}`}>
                    {line || " "}
                  </div>
                );
              })}
            </pre>
          </div>
        );
      })}
    </div>
  );
}
