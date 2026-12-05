"use client";

import React, { useState } from "react";
import {
  Brain,
  CheckSquare,
  Square,
  Lightbulb,
  MapPin,
  Send,
  Loader2,
  MessageSquareCode,
} from "lucide-react";
import {
  GuidedInvestigationReport,
  MentorChatResponse,
} from "@/types/traceforge";

interface SocraticCoachPanelProps {
  report: GuidedInvestigationReport;
  bugReport: string;
  activeFileContent?: string;
  apiBase: string;
}

export function SocraticCoachPanel({
  report,
  bugReport,
  activeFileContent,
  apiBase,
}: SocraticCoachPanelProps) {
  const [checkedQuestions, setCheckedQuestions] = useState<number[]>([]);
  const [unlockedHintLevel, setUnlockedHintLevel] = useState<number>(0);
  const [mentorQuestion, setMentorQuestion] = useState("");
  const [mentorLoading, setMentorLoading] = useState(false);
  const [mentorHistory, setMentorHistory] = useState<
    Array<{ role: "user" | "mentor"; text: string }>
  >([]);

  const toggleQuestion = (id: number) => {
    setCheckedQuestions((prev) =>
      prev.includes(id) ? prev.filter((q) => q !== id) : [...prev, id]
    );
  };

  const maxHintLevel = report.progressive_hints.length;
  const visibleHints = report.progressive_hints.filter(
    (h) => h.level <= unlockedHintLevel
  );

  const handleAskMentor = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = mentorQuestion.trim();
    if (!q || mentorLoading) return;

    setMentorHistory((prev) => [...prev, { role: "user", text: q }]);
    setMentorQuestion("");
    setMentorLoading(true);

    try {
      const res = await fetch(`${apiBase}/api/mentor-chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          bug_report: bugReport,
          issue_explanation: report.issue_explanation,
          user_question: q,
          current_code_context: activeFileContent ?? "",
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "Mentor request failed");
      }
      const data: MentorChatResponse = await res.json();
      setMentorHistory((prev) => [
        ...prev,
        { role: "mentor", text: data.guidance },
      ]);
    } catch (err) {
      setMentorHistory((prev) => [
        ...prev,
        {
          role: "mentor",
          text:
            err instanceof Error
              ? `Unable to reach mentor: ${err.message}`
              : "Unable to reach mentor.",
        },
      ]);
    } finally {
      setMentorLoading(false);
    }
  };

  return (
    <div className="rounded-xl border border-zinc-800 bg-[#111114]/95 p-5 shadow-lg space-y-5">
      {/* Header & Conceptual Explanation */}
      <div>
        <div className="flex items-center gap-2 mb-2">
          <Brain className="w-4 h-4 text-indigo-400" />
          <h2 className="text-sm font-semibold tracking-wide text-zinc-100 uppercase">
            Socratic Debugging Coach
          </h2>
        </div>
        <p className="text-xs text-zinc-300 leading-relaxed rounded-lg border border-zinc-800 bg-[#09090b] p-3.5">
          {report.issue_explanation}
        </p>
      </div>

      {/* Suspected Code Regions */}
      {report.suspected_locations.length > 0 && (
        <div>
          <div className="flex items-center gap-2 mb-2">
            <MapPin className="w-3.5 h-3.5 text-rose-400" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Suspected Code Regions
            </h3>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {report.suspected_locations.map((loc, idx) => (
              <div
                key={`${loc.file_path}-${idx}`}
                className="rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-indigo-300 truncate">
                    {loc.file_path}:{loc.line_range}
                  </span>
                  <span className="font-mono text-[11px] text-emerald-400 shrink-0">
                    {Math.round(loc.confidence * 100)}%
                  </span>
                </div>
                <div className="mt-0.5 font-mono text-[11px] text-zinc-400">
                  {loc.function_name}()
                </div>
                <p className="mt-1 text-[11px] text-zinc-400">{loc.focus_area}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Socratic Diagnostic Questions Checklist */}
      {report.socratic_questions.length > 0 && (
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400 mb-2">
            Diagnostic Questions Checklist
          </h3>
          <div className="space-y-2">
            {report.socratic_questions.map((sq) => {
              const checked = checkedQuestions.includes(sq.id);
              return (
                <button
                  key={sq.id}
                  type="button"
                  onClick={() => toggleQuestion(sq.id)}
                  className={`w-full text-left flex items-start gap-2.5 rounded-lg border px-3 py-2.5 text-xs transition ${
                    checked
                      ? "border-emerald-500/30 bg-emerald-500/5 text-zinc-400"
                      : "border-zinc-800 bg-[#09090b] text-zinc-200 hover:border-zinc-700"
                  }`}
                >
                  {checked ? (
                    <CheckSquare className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <Square className="w-4 h-4 text-zinc-500 shrink-0 mt-0.5" />
                  )}
                  <div className="flex-1">
                    <div className={checked ? "line-through" : ""}>
                      {sq.question}
                    </div>
                    <div className="mt-1 flex items-center gap-2 text-[10px] font-mono text-zinc-500">
                      <span>{sq.target_file}</span>
                      <span>·</span>
                      <span>{sq.hint_focus}</span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Progressive Hints Reveal */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Lightbulb className="w-3.5 h-3.5 text-amber-400" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Progressive Hints ({unlockedHintLevel}/{maxHintLevel})
            </h3>
          </div>
          {unlockedHintLevel < maxHintLevel && (
            <button
              type="button"
              onClick={() => setUnlockedHintLevel((l) => Math.min(maxHintLevel, l + 1))}
              className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-xs font-medium text-amber-300 hover:bg-amber-500/20 transition"
            >
              <Lightbulb className="w-3.5 h-3.5" />
              Unlock Next Hint (Level {unlockedHintLevel + 1})
            </button>
          )}
        </div>

        {visibleHints.map((h) => (
          <div
            key={h.level}
            className="rounded-lg border border-amber-500/20 bg-amber-500/5 px-3.5 py-2.5 text-xs"
          >
            <div className="font-semibold text-amber-300 mb-0.5">
              Level {h.level}: {h.title}
            </div>
            <p className="text-zinc-300 leading-relaxed">{h.hint}</p>
          </div>
        ))}
      </div>

      {/* Ask Mentor Chat */}
      <div className="border-t border-zinc-800 pt-4 space-y-2.5">
        <div className="flex items-center gap-2">
          <MessageSquareCode className="w-3.5 h-3.5 text-indigo-400" />
          <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
            Ask Socratic Mentor
          </h3>
        </div>

        {mentorHistory.length > 0 && (
          <div className="max-h-44 overflow-y-auto space-y-2 rounded-lg border border-zinc-800 bg-[#09090b] p-3">
            {mentorHistory.map((msg, idx) => (
              <div
                key={idx}
                className={`text-xs leading-relaxed ${
                  msg.role === "user" ? "text-indigo-300" : "text-zinc-300"
                }`}
              >
                <span className="font-semibold uppercase text-[10px] mr-1.5 text-zinc-500">
                  {msg.role === "user" ? "You:" : "Mentor:"}
                </span>
                {msg.text}
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleAskMentor} className="flex gap-2">
          <input
            type="text"
            value={mentorQuestion}
            onChange={(e) => setMentorQuestion(e.target.value)}
            placeholder="Ask why a branch behaves unexpectedly (mentor won't leak the code)..."
            className="flex-1 rounded-lg border border-zinc-800 bg-[#09090b] px-3 py-2 text-xs text-zinc-100 placeholder-zinc-600 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={mentorLoading || !mentorQuestion.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-800 px-3 py-2 text-xs font-medium text-zinc-200 hover:bg-zinc-700 transition disabled:opacity-40"
          >
            {mentorLoading ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Send className="w-3.5 h-3.5" />
            )}
            Ask
          </button>
        </form>
      </div>
    </div>
  );
}
