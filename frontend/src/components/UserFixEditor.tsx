"use client";

import React from "react";
import { Code2, Play, RotateCcw, Loader2 } from "lucide-react";
import { EditableFile } from "@/types/traceforge";

interface UserFixEditorProps {
  files: EditableFile[];
  originalFiles: EditableFile[];
  activeFilePath: string;
  setActiveFilePath: (path: string) => void;
  onUpdateFile: (filePath: string, newContent: string) => void;
  onResetFile: (filePath: string) => void;
  onVerifyFix: () => void;
  isVerifying: boolean;
}

export function UserFixEditor({
  files,
  originalFiles,
  activeFilePath,
  setActiveFilePath,
  onUpdateFile,
  onResetFile,
  onVerifyFix,
  isVerifying,
}: UserFixEditorProps) {
  const activeFile = files.find((f) => f.file_path === activeFilePath) ?? files[0];
  const originalFile = originalFiles.find(
    (f) => f.file_path === activeFile?.file_path
  );
  const isModified =
    activeFile && originalFile && activeFile.content !== originalFile.content;

  if (!activeFile) {
    return null;
  }

  const lineCount = activeFile.content.split("\n").length;

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114]/95 p-5 shadow-lg space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Code2 className="w-4 h-4 text-emerald-400" />
          <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
            Your Fix Workbench
          </h2>
        </div>

        <div className="flex items-center gap-2">
          {isModified && (
            <button
              type="button"
              onClick={() => onResetFile(activeFile.file_path)}
              disabled={isVerifying}
              className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-800/80 px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-700 transition"
            >
              <RotateCcw className="w-3 h-3" />
              Reset File
            </button>
          )}
          <button
            type="button"
            onClick={onVerifyFix}
            disabled={isVerifying}
            className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow hover:bg-emerald-500 transition disabled:opacity-50"
          >
            {isVerifying ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                Verifying in Sandbox...
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-current" />
                Run Sandbox &amp; Verify My Fix
              </>
            )}
          </button>
        </div>
      </div>

      {/* File Tabs */}
      <div className="flex flex-wrap gap-1 border-b border-zinc-800 pb-2">
        {files.map((f) => {
          const orig = originalFiles.find((o) => o.file_path === f.file_path);
          const dirty = orig && orig.content !== f.content;
          const active = f.file_path === activeFile.file_path;
          return (
            <button
              key={f.file_path}
              type="button"
              onClick={() => setActiveFilePath(f.file_path)}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-mono transition ${
                active
                  ? "bg-zinc-800 text-white border border-zinc-700"
                  : "text-zinc-400 hover:text-zinc-200 border border-transparent"
              }`}
            >
              {f.file_path}
              {dirty && (
                <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
              )}
            </button>
          );
        })}
      </div>

      {/* Code Editor with Line Numbers */}
      <div className="flex rounded-lg border border-zinc-800 bg-[#09090b] overflow-hidden">
        <div
          aria-hidden="true"
          className="select-none border-r border-zinc-800 bg-zinc-900/40 px-2.5 py-3 text-right font-mono text-xs leading-5 text-zinc-600"
        >
          {Array.from({ length: lineCount }, (_, idx) => (
            <div key={idx}>{idx + 1}</div>
          ))}
        </div>
        <textarea
          value={activeFile.content}
          onChange={(e) => onUpdateFile(activeFile.file_path, e.target.value)}
          spellCheck={false}
          rows={Math.max(12, Math.min(24, lineCount + 1))}
          className="w-full resize-y bg-transparent p-3 font-mono text-xs leading-5 text-zinc-100 focus:outline-none"
        />
      </div>
    </div>
  );
}
