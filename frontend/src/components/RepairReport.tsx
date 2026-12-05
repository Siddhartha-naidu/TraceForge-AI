"use client";

import React from "react";
import {
  ShieldCheck,
  ShieldAlert,
  Cpu,
  FlaskConical,
  AlertTriangle,
  Sparkles,
} from "lucide-react";
import {
  GuidedInvestigationReport,
  VerifyUserFixResponse,
} from "@/types/traceforge";

interface RepairReportProps {
  report: GuidedInvestigationReport;
  verification: VerifyUserFixResponse | null;
}

export function RepairReport({ report, verification }: RepairReportProps) {
  const isVerified = verification?.verified ?? false;

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114]/95 p-5 shadow-lg space-y-5">
      {/* Executive Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800 pb-4">
        <div className="flex items-center gap-3">
          {verification ? (
            isVerified ? (
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/15 border border-emerald-500/30">
                <ShieldCheck className="w-5 h-5 text-emerald-400" />
              </div>
            ) : (
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-rose-500/15 border border-rose-500/30">
                <ShieldAlert className="w-5 h-5 text-rose-400" />
              </div>
            )
          ) : (
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-indigo-500/15 border border-indigo-500/30">
              <Sparkles className="w-5 h-5 text-indigo-400" />
            </div>
          )}

          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-zinc-100">
                Sandbox Verification Report
              </h2>
              <span
                className={`rounded-full px-2.5 py-0.5 text-xs font-bold tracking-wide ${
                  !verification
                    ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30"
                    : isVerified
                    ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                    : "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                }`}
              >
                {verification ? verification.status : "AWAITING YOUR FIX"}
              </span>
            </div>
            <p className="text-xs text-zinc-400 mt-0.5">
              {verification
                ? isVerified
                  ? "All tests and reproduction checks passed with zero regressions!"
                  : "Some tests are still failing—review the Socratic feedback below."
                : "Edit the buggy file(s) in Your Fix Workbench and run the sandbox to prove your fix."}
            </p>
          </div>
        </div>

        {/* Runner Mode & Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-xs font-mono text-zinc-300">
            <Cpu className="w-3.5 h-3.5 text-indigo-400" />
            {verification?.runner_mode ?? report.runner_mode}
          </span>
          {verification && (
            <span
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium border ${
                verification.regression_free
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : "border-rose-500/30 bg-rose-500/10 text-rose-300"
              }`}
            >
              {verification.regression_free ? "Zero Regressions" : "Tests Failing"}
            </span>
          )}
        </div>
      </div>

      {/* Before vs After Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Baseline (Before)
          </div>
          <div className="mt-1.5 flex items-baseline gap-3">
            <span className="text-xl font-bold text-zinc-100">
              {report.baseline_tests.passed}/{report.baseline_tests.total}
            </span>
            <span className="text-xs font-mono text-rose-400">
              {report.baseline_tests.failed} failed
            </span>
          </div>
        </div>

        <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Your Fix (After)
          </div>
          {verification ? (
            <div className="mt-1.5 flex items-baseline gap-3">
              <span
                className={`text-xl font-bold ${
                  isVerified ? "text-emerald-400" : "text-amber-400"
                }`}
              >
                {verification.after_tests.passed}/{verification.after_tests.total}
              </span>
              <span
                className={`text-xs font-mono ${
                  verification.after_tests.failed === 0
                    ? "text-emerald-400"
                    : "text-rose-400"
                }`}
              >
                {verification.after_tests.failed} failed
              </span>
            </div>
          ) : (
            <div className="mt-1.5 text-xs font-mono text-zinc-500">
              Not run yet
            </div>
          )}
        </div>

        <div className="rounded-lg border border-zinc-800 bg-[#09090b] p-3.5">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
            Repro Test Proof
          </div>
          <div className="mt-1.5 flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-indigo-400" />
            <span className="text-sm font-semibold text-zinc-100">
              {verification
                ? verification.repro_test_passed
                  ? "Failed Before → Passed After"
                  : "Still Failing"
                : report.repro_test_verified
                ? "Verified Failing on Baseline"
                : "Generated"}
            </span>
          </div>
        </div>
      </div>

      {/* Socratic Follow-up Feedback when user's fix still fails */}
      {verification && !verification.verified && verification.failing_feedback && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3.5 text-xs text-amber-200 leading-relaxed">
          <div className="font-semibold text-amber-300 mb-1">
            Follow-up Socratic Hint
          </div>
          {verification.failing_feedback}
        </div>
      )}

      {/* Reproduction Test Code */}
      {report.reproduction_test_code && (
        <div className="rounded-lg border border-zinc-800 bg-[#09090b] overflow-hidden">
          <div className="border-b border-zinc-800 bg-zinc-900/60 px-3.5 py-2 flex items-center justify-between">
            <span className="font-mono text-xs text-indigo-300">
              {report.reproduction_test_filename}
            </span>
            <span className="text-[11px] text-zinc-500">
              Standalone Pytest Reproduction
            </span>
          </div>
          <pre className="overflow-x-auto p-3.5 text-xs font-mono text-zinc-300 leading-5">
            {report.reproduction_test_code}
          </pre>
        </div>
      )}

      {/* Honest Known Limitations */}
      {report.known_limitations.length > 0 && (
        <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3.5">
          <div className="flex items-center gap-2 text-xs font-semibold text-amber-300 mb-1.5">
            <AlertTriangle className="w-4 h-4" />
            Honest Known Limitations
          </div>
          <ul className="list-disc list-inside space-y-1 text-xs text-zinc-300">
            {report.known_limitations.map((lim, idx) => (
              <li key={idx}>{lim}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
