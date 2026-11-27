"use client";

import Link from "next/link";
import { CheckCircle2, Circle, Clock } from "lucide-react";
import { LESSONS, LEVELS } from "@/lib/learning";
import { useProgress } from "./useProgress";

/** Parcours par niveau avec progression (mémorisée dans le navigateur). */
export function LearningCatalog() {
  const { done } = useProgress();
  const total = LESSONS.length;
  const finished = LESSONS.filter((l) => done.includes(l.slug)).length;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <div className="flex items-center justify-between text-xs text-muted">
          <span>
            Progression : {finished} / {total} chapitres
          </span>
          <span>{Math.round((finished / total) * 100)} %</span>
        </div>
        <div className="mt-1 h-2 rounded-full bg-surface" role="progressbar" aria-valuenow={finished} aria-valuemin={0} aria-valuemax={total} aria-label="Chapitres terminés">
          <div className="h-2 rounded-full bg-burgundy transition-all" style={{ width: `${(finished / total) * 100}%` }} />
        </div>
      </div>

      {LEVELS.map((level, li) => {
        const lessons = LESSONS.filter((l) => l.level === level.id);
        return (
          <section key={level.id}>
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-base font-semibold">
                <span className="mr-2 rounded-full bg-accent-soft px-2 py-0.5 text-xs font-medium text-accent">Niveau {li + 1}</span>
                {level.label}
              </h2>
              <p className="text-xs text-muted">{level.description}</p>
            </div>
            <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {lessons.map((lesson) => {
                const n = LESSONS.indexOf(lesson) + 1;
                const isDone = done.includes(lesson.slug);
                return (
                  <li key={lesson.slug}>
                    <Link
                      href={`/learning/${lesson.slug}`}
                      className="flex h-full flex-col gap-2 rounded-2xl border border-border bg-card p-4 transition-colors hover:border-accent hover:bg-accent-soft/40"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-semibold">
                          <span className="text-muted">{n}.</span> {lesson.title}
                        </p>
                        {isDone ? (
                          <CheckCircle2 className="size-4 shrink-0 text-positive" aria-label="Terminé" />
                        ) : (
                          <Circle className="size-4 shrink-0 text-muted" aria-label="À lire" />
                        )}
                      </div>
                      <p className="text-xs text-muted">{lesson.summary}</p>
                      <p className="mt-auto flex items-center gap-1 text-[11px] text-muted">
                        <Clock className="size-3" aria-hidden /> {lesson.minutes} min · quiz de {lesson.quiz.length} questions
                      </p>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </section>
        );
      })}
    </div>
  );
}
