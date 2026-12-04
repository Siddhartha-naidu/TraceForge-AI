"use client";

import React from "react";
import { Network, FileCode, ArrowRight } from "lucide-react";
import { ASTIndex } from "@/types/traceforge";

interface AstGraphViewProps {
  astIndex: ASTIndex;
}

export function AstGraphView({ astIndex }: AstGraphViewProps) {
  if (!astIndex.files.length) {
    return (
      <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 text-xs text-zinc-500">
        No AST symbols indexed.
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114] p-5 shadow-lg space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Network className="w-4 h-4 text-indigo-400" />
          <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
            AST Codebase Intelligence
          </h2>
        </div>
        <span className="text-xs font-mono text-zinc-400">
          {astIndex.files.length} files · {astIndex.call_edges.length} call edges
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {astIndex.files.map((file) => (
          <div
            key={file.file_path}
            className="rounded-lg border border-zinc-800 bg-[#09090b] p-3.5"
          >
            <div className="flex items-center justify-between mb-2">
              <span className="inline-flex items-center gap-1.5 font-mono text-xs font-semibold text-indigo-300">
                <FileCode className="w-3.5 h-3.5" />
                {file.file_path}
              </span>
              <span className="text-[11px] font-mono text-zinc-500">
                {file.line_count}L
              </span>
            </div>

            {file.imports.length > 0 && (
              <div className="mb-2 flex flex-wrap gap-1">
                {file.imports.slice(0, 5).map((imp, idx) => (
                  <span
                    key={idx}
                    className="rounded bg-zinc-900 border border-zinc-800 px-1.5 py-0.5 text-[10px] font-mono text-zinc-400"
                  >
                    import {imp}
                  </span>
                ))}
              </div>
            )}

            <div className="space-y-1.5">
              {file.symbols.map((sym, idx) => (
                <div
                  key={`${sym.name}-${idx}`}
                  className="rounded border border-zinc-800/70 bg-zinc-900/40 px-2.5 py-1.5 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-zinc-200">
                      <span className="text-zinc-500 mr-1.5">{sym.kind}</span>
                      {sym.name}
                    </span>
                    <span className="text-[10px] font-mono text-zinc-500">
                      L{sym.start_line}-{sym.end_line}
                    </span>
                  </div>
                  {sym.calls.length > 0 && (
                    <div className="mt-1 flex flex-wrap items-center gap-1 text-[10px] font-mono text-zinc-400">
                      <ArrowRight className="w-3 h-3 text-indigo-400 shrink-0" />
                      {sym.calls.slice(0, 5).join(", ")}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
