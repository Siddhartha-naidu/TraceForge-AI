"use client";

import React from "react";
import {
  Play,
  GitBranch,
  FileArchive,
  Sparkles,
  Upload,
  Loader2,
  Bug,
  Repeat,
} from "lucide-react";
import { SourceType } from "@/types/traceforge";

interface InputPanelProps {
  sourceType: SourceType;
  setSourceType: (t: SourceType) => void;
  githubUrl: string;
  setGithubUrl: (u: string) => void;
  zipFile: File | null;
  setZipFile: (f: File | null) => void;
  bugReport: string;
  setBugReport: (b: string) => void;
  isRunning: boolean;
  onRun: () => void;
}

const FULL_DEMO_BUG_REPORT =
  "Users report four production bugs across the demo service:\n" +
  "1. Calling ShoppingCart.average_item_price() on an empty cart crashes with ZeroDivisionError instead of returning 0.0.\n" +
  "2. Applying coupon code 'SAVE20' gives an 80% discount instead of a 20% discount.\n" +
  "3. Auth tokens remain valid at the exact expiration timestamp (issued_at + ttl_seconds).\n" +
  "4. Calling collect_valid_events() with negative sentinel values hangs in an infinite loop.";

const LOOP_DEMO_BUG_REPORT =
  "Our event stream processor `collect_valid_events` in `app/loop_processor.py` hangs indefinitely and times out whenever the input list contains negative sentinel values (e.g., [10, -1, 20]). Positive-only lists work fine.";

export function InputPanel({
  sourceType,
  setSourceType,
  githubUrl,
  setGithubUrl,
  zipFile,
  setZipFile,
  bugReport,
  setBugReport,
  isRunning,
  onRun,
}: InputPanelProps) {
  const tabs: Array<{ id: SourceType; label: string; icon: React.ReactNode }> = [
    { id: "demo", label: "Demo Repo", icon: <Sparkles className="w-4 h-4" /> },
    { id: "github", label: "GitHub URL", icon: <GitBranch className="w-4 h-4" /> },
    { id: "zip", label: "ZIP Upload", icon: <FileArchive className="w-4 h-4" /> },
  ];

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114]/95 p-5 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-2">
          <Bug className="w-4 h-4 text-indigo-400" />
          <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
            Target Codebase &amp; Bug Report
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setSourceType("demo");
              setBugReport(FULL_DEMO_BUG_REPORT);
            }}
            disabled={isRunning}
            className="inline-flex items-center gap-1 rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-1 text-[11px] font-medium text-indigo-300 hover:bg-indigo-500/20 transition disabled:opacity-50"
          >
            <Sparkles className="w-3 h-3" />
            4-Bug Demo
          </button>
          <button
            type="button"
            onClick={() => {
              setSourceType("demo");
              setBugReport(LOOP_DEMO_BUG_REPORT);
            }}
            disabled={isRunning}
            className="inline-flex items-center gap-1 rounded-md border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-[11px] font-medium text-amber-300 hover:bg-amber-500/20 transition disabled:opacity-50"
          >
            <Repeat className="w-3 h-3" />
            Infinite Loop Bug
          </button>
        </div>
      </div>

      {/* Source Tabs */}
      <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#09090b] p-1 border border-zinc-800/80 mb-4">
        {tabs.map((tab) => {
          const active = sourceType === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              disabled={isRunning}
              onClick={() => setSourceType(tab.id)}
              className={`flex items-center justify-center gap-2 rounded-md py-2 text-xs font-medium transition ${
                active
                  ? "bg-zinc-800 text-white shadow-sm"
                  : "text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Source Input */}
      {sourceType === "demo" && (
        <div className="mb-4 rounded-lg border border-zinc-800 bg-[#09090b] px-3.5 py-3 text-xs text-zinc-300">
          <div className="flex items-center justify-between">
            <span className="font-mono text-indigo-300">demo-target-repo/</span>
            <span className="rounded bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300 border border-amber-500/20">
              15 tests (11 pass / 4 fail)
            </span>
          </div>
          <p className="mt-1.5 text-zinc-400">
            Includes <code className="text-zinc-200">cart.py</code>,{" "}
            <code className="text-zinc-200">auth.py</code>, and{" "}
            <code className="text-zinc-200">loop_processor.py</code> with
            intentional logic, boundary, and infinite-loop bugs to solve yourself.
          </p>
        </div>
      )}

      {sourceType === "github" && (
        <div className="mb-4">
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Public GitHub Repository URL
          </label>
          <input
            type="url"
            value={githubUrl}
            onChange={(e) => setGithubUrl(e.target.value)}
            disabled={isRunning}
            placeholder="https://github.com/owner/repository"
            className="w-full rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-sm text-zinc-100 placeholder-zinc-600 focus:border-indigo-500 focus:outline-none font-mono"
          />
        </div>
      )}

      {sourceType === "zip" && (
        <div className="mb-4">
          <label className="block text-xs font-medium text-zinc-400 mb-1.5">
            Upload Python Repository (.zip, max 25 MB, Zip-Slip protected)
          </label>
          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-zinc-700 bg-[#09090b] px-4 py-4 text-xs text-zinc-400 hover:border-indigo-500/60 hover:text-zinc-200 transition">
            <Upload className="w-4 h-4 text-indigo-400" />
            <span>
              {zipFile ? (
                <span className="font-mono text-zinc-200">{zipFile.name}</span>
              ) : (
                "Click to select a .zip archive"
              )}
            </span>
            <input
              type="file"
              accept=".zip"
              disabled={isRunning}
              onChange={(e) => setZipFile(e.target.files?.[0] ?? null)}
              className="hidden"
            />
          </label>
        </div>
      )}

      {/* Bug Report Textarea */}
      <div className="mb-4">
        <label className="block text-xs font-medium text-zinc-400 mb-1.5">
          Natural-Language Bug Report
        </label>
        <textarea
          rows={5}
          value={bugReport}
          onChange={(e) => setBugReport(e.target.value)}
          disabled={isRunning}
          placeholder="Describe the failing behavior, infinite loops, or expected vs. actual outcomes..."
          className="w-full rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2.5 text-sm text-zinc-100 placeholder-zinc-600 focus:border-indigo-500 focus:outline-none leading-relaxed"
        />
      </div>

      {/* Submit Button */}
      <button
        type="button"
        onClick={onRun}
        disabled={
          isRunning ||
          !bugReport.trim() ||
          (sourceType === "github" && !githubUrl.trim()) ||
          (sourceType === "zip" && !zipFile)
        }
        className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-md hover:bg-indigo-500 transition disabled:opacity-40 disabled:cursor-not-allowed"
      >
        {isRunning ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Running Guided Investigation...
          </>
        ) : (
          <>
            <Play className="w-4 h-4 fill-current" />
            Start Guided Investigation
          </>
        )}
      </button>
    </div>
  );
}
