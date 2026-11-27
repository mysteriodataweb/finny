"use client";

import { CheckCircle2, XCircle } from "lucide-react";
import { useState } from "react";
import type { QuizQuestion } from "@/lib/learning";
import { useProgress } from "./useProgress";

/** Quiz de fin de chapitre : une réponse par question, explication immédiate. */
export function LessonQuiz({ slug, quiz }: { slug: string; quiz: QuizQuestion[] }) {
  const [answers, setAnswers] = useState<(number | null)[]>(() => quiz.map(() => null));
  const { done, toggle } = useProgress();
  const answered = answers.filter((a) => a !== null).length;
  const score = answers.filter((a, i) => a === quiz[i].answer).length;
  const isDone = done.includes(slug);

  return (
    <div className="flex flex-col gap-5">
      {quiz.map((q, i) => {
        const chosen = answers[i];
        return (
          <fieldset key={q.q} className="flex flex-col gap-2">
            <legend className="mb-1 text-sm font-medium">
              {i + 1}. {q.q}
            </legend>
            {q.choices.map((c, j) => {
              const picked = chosen === j;
              const correct = j === q.answer;
              const state = chosen === null ? "" : correct ? "border-positive bg-positive/10" : picked ? "border-negative bg-negative/10" : "opacity-60";
              return (
                <button
                  key={c}
                  type="button"
                  disabled={chosen !== null}
                  onClick={() => setAnswers((prev) => prev.map((a, k) => (k === i ? j : a)))}
                  aria-pressed={picked}
                  className={`flex items-center justify-between gap-2 rounded-xl border border-border px-3 py-2 text-left text-sm hover:bg-surface disabled:cursor-default ${state}`}
                >
                  <span>{c}</span>
                  {chosen !== null && correct && <CheckCircle2 className="size-4 shrink-0 text-positive" aria-label="Bonne réponse" />}
                  {chosen !== null && picked && !correct && <XCircle className="size-4 shrink-0 text-negative" aria-label="Mauvaise réponse" />}
                </button>
              );
            })}
            {chosen !== null && (
              <p className={`text-xs ${chosen === q.answer ? "text-positive" : "text-negative"}`}>
                {chosen === q.answer ? "Bonne réponse. " : "Pas tout à fait. "}
                <span className="text-muted">{q.why}</span>
              </p>
            )}
          </fieldset>
        );
      })}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
        <p className="text-sm">
          {answered < quiz.length ? `${answered} / ${quiz.length} réponses` : `Score : ${score} / ${quiz.length}${score === quiz.length ? " — bravo !" : ""}`}
        </p>
        <div className="flex gap-2">
          {answered > 0 && (
            <button type="button" onClick={() => setAnswers(quiz.map(() => null))} className="rounded-lg px-3 py-1.5 text-xs text-muted hover:bg-surface">
              Recommencer
            </button>
          )}
          <button
            type="button"
            onClick={() => toggle(slug, !isDone)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${isDone ? "bg-surface text-foreground" : "bg-burgundy text-white hover:bg-deep-red"}`}
          >
            {isDone ? "Chapitre terminé ✓ (annuler)" : "Marquer le chapitre comme terminé"}
          </button>
        </div>
      </div>
    </div>
  );
}
