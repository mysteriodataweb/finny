import { readFile } from "node:fs/promises";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { ArrowLeft, ArrowRight, Clock } from "lucide-react";
import { ChatPanel } from "@/components/chat/ChatPanel";
import { LessonQuiz } from "@/components/learning/LessonQuiz";
import { Card } from "@/components/ui/Card";
import { LESSONS, LEVELS, getLesson, neighbours } from "@/lib/learning";

// Une page statique par chapitre, générée au build ; une adresse inconnue renvoie 404 (notFound ci-dessous).
export async function generateStaticParams() {
  return LESSONS.map((l) => ({ slug: l.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const lesson = getLesson(slug);
  return { title: lesson ? `${lesson.title} — Finny Guard` : "Cours — Finny Guard", description: lesson?.summary };
}

async function readLesson(file: string): Promise<string> {
  "use cache"; // mode cacheComponents : la lecture du fichier est mise en cache (contenu figé au build)
  // Contenu lu au moment du build (pages statiques) : frontend/content/learning/<fichier>.md
  return readFile(path.join(process.cwd(), "content", "learning", file), "utf8");
}

export default async function LessonPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const lesson = getLesson(slug);
  if (!lesson) notFound();
  const markdown = await readLesson(lesson.file);
  const level = LEVELS.find((l) => l.id === lesson.level);
  const { prev, next } = neighbours(slug);
  const n = LESSONS.indexOf(lesson) + 1;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <div>
        <Link href="/learning" className="inline-flex items-center gap-1 text-xs text-accent hover:underline">
          <ArrowLeft className="size-3.5" aria-hidden /> Tous les cours
        </Link>
        <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="rounded-full bg-accent-soft px-2 py-0.5 font-medium text-accent">{level?.label}</span>
          <span>Chapitre {n} / {LESSONS.length}</span>
          <span className="inline-flex items-center gap-1">
            <Clock className="size-3" aria-hidden /> {lesson.minutes} min
          </span>
        </p>
        <h1 className="mt-2 text-2xl font-bold tracking-tight">{lesson.title}</h1>
        <p className="mt-1 text-sm text-muted">{lesson.summary}</p>
      </div>

      <article className="finny-markdown finny-lesson rounded-2xl border border-border bg-card p-5 sm:p-7">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{markdown}</ReactMarkdown>
      </article>

      <Card title="Testez-vous">
        <LessonQuiz slug={lesson.slug} quiz={lesson.quiz} />
      </Card>

      <Card title="Une question ? Demandez à Finny">
        <ChatPanel suggestions={lesson.ask} placeholder="Posez votre question sur ce chapitre (français ou anglais)" />
      </Card>

      <nav className="flex flex-wrap justify-between gap-3 text-sm" aria-label="Chapitres">
        {prev ? (
          <Link href={`/learning/${prev.slug}`} className="inline-flex items-center gap-1 rounded-xl px-3 py-2 text-accent hover:bg-accent-soft">
            <ArrowLeft className="size-4" aria-hidden /> {prev.title}
          </Link>
        ) : (
          <span />
        )}
        {next && (
          <Link href={`/learning/${next.slug}`} className="inline-flex items-center gap-1 rounded-xl bg-burgundy px-3 py-2 text-white hover:bg-deep-red">
            {next.title} <ArrowRight className="size-4" aria-hidden />
          </Link>
        )}
      </nav>
      <p className="text-[11px] text-muted">
        Cours pédagogique général : les exemples chiffrés sont fictifs ; ce n&apos;est pas un conseil en investissement.
      </p>
    </div>
  );
}
