"use client";

import { useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Bot, Loader2, Send, UserRound, Wrench } from "lucide-react";
import type { ChatMessage, ChatResponse, OrderProposal, ToolUsed } from "@/lib/api";
import { ApiError, SOURCE_LABELS, apiPost } from "@/lib/api";
import type { AllocationResult } from "@/lib/guard";
import { ChainSubmit } from "@/components/guard/ChainSubmit";
import { DecisionCard } from "@/components/guard/DecisionCard";
import { ListenButton } from "./ListenButton";
import { ProposalCard } from "./ProposalCard";
import { VoiceButton } from "./VoiceButton";

type Entry = ChatMessage & { tools?: ToolUsed[]; proposals?: OrderProposal[]; allocations?: AllocationResult[]; language?: string | null; error?: boolean };

const TOOL_LABELS: Record<string, string> = {
  get_market_overview: "Indices (ETF)",
  get_quotes: "Cotations",
  get_price_history_stats: "Historique + statistiques",
  get_market_news: "Actualités",
  get_company_news: "Actualités entreprise",
  get_economic_indicators: "Indicateurs FRED",
  list_allowed_web_domains: "Domaines web",
  search_official_page: "Page officielle (recherche)",
  read_official_page: "Page officielle",
  get_market_movements: "Mouvements détectés",
  get_earnings_calendar: "Calendrier des résultats",
  get_virtual_portfolio: "Portefeuille virtuel",
  propose_virtual_order: "Proposition d'ordre",
  propose_allocation: "Proposition d'allocation",
};

/** Conversation avec l'agent Finny (Groq). Les données passent par les outils du backend, avec leurs sources. */
export function ChatPanel({ suggestions, placeholder }: { suggestions: string[]; placeholder: string }) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    const history: ChatMessage[] = entries
      .filter((e) => !e.error)
      .slice(-6)
      .map(({ role, content }) => ({ role, content }));
    setEntries((prev) => [...prev, { role: "user", content: message }]);
    setInput("");
    setBusy(true);
    try {
      const res = await apiPost<ChatResponse>("/api/chat", { message, history });
      setEntries((prev) => [...prev, { role: "assistant", content: res.answer, tools: res.tools_used, proposals: res.proposals, allocations: res.allocations, language: res.language }]);
    } catch (e) {
      const err = e instanceof ApiError ? e : new ApiError(String(e), 0);
      const text =
        err.status === 429
          ? `Quota atteint (plan gratuit) : réessayez dans ${err.retryAfter ?? 60} s.`
          : err.status === 503
            ? `Agent indisponible : ${err.message}`
            : err.message;
      setEntries((prev) => [...prev, { role: "assistant", content: text, error: true }]);
    } finally {
      setBusy(false);
      requestAnimationFrame(() => bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }));
    }
  }

  return (
    <div className="flex flex-col gap-4">
      {entries.length === 0 && (
        <div className="flex flex-wrap gap-2">
          {suggestions.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => send(s)}
              className="rounded-full bg-surface px-3 py-1.5 text-left text-xs text-foreground transition-colors hover:bg-accent-soft"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="flex flex-col gap-4" aria-live="polite">
        {entries.map((e, i) => (
          <div key={i} className={`flex gap-3 ${e.role === "user" ? "flex-row-reverse" : ""}`}>
            <div
              className={`grid size-8 shrink-0 place-items-center rounded-full ${
                e.role === "user" ? "bg-surface text-muted" : "bg-burgundy text-white"
              }`}
              aria-hidden
            >
              {e.role === "user" ? <UserRound className="size-4" /> : <Bot className="size-4" />}
            </div>
            <div
              className={`min-w-0 max-w-[85%] rounded-2xl px-4 py-3 text-sm ${
                e.role === "user" ? "bg-burgundy text-white" : e.error ? "bg-negative/10 text-negative" : "bg-surface"
              }`}
            >
              {e.role === "assistant" && !e.error ? (
                <div className="finny-markdown">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{e.content}</ReactMarkdown>
                </div>
              ) : (
                <p className="whitespace-pre-wrap">{e.content}</p>
              )}
              {e.role === "assistant" && !e.error && (
                <div className="mt-2">
                  <ListenButton text={e.content} language={e.language ?? null} />
                </div>
              )}
              {e.proposals?.map((p, j) => <ProposalCard key={j} proposal={p} />)}
              {e.allocations?.map((a, j) => (
                <div key={j}>
                  <DecisionCard decision={a.decision} rationale={a.proposal.rationale} />
                  <ChainSubmit allocations={a.proposal.allocations} rationale={a.proposal.rationale} />
                </div>
              ))}
              {e.tools && e.tools.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border pt-2">
                  {e.tools.map((t, j) => (
                    <span
                      key={j}
                      title={t.error ?? undefined}
                      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] ${
                        t.ok ? "bg-card text-muted" : "bg-negative/10 text-negative"
                      }`}
                    >
                      <Wrench className="size-3" aria-hidden />
                      {TOOL_LABELS[t.name] ?? t.name}
                      {t.source ? ` · ${SOURCE_LABELS[t.source] ?? t.source}` : ""}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <p className="flex items-center gap-2 text-xs text-muted">
            <Loader2 className="size-4 animate-spin" aria-hidden /> Finny consulte les données…
          </p>
        )}
        <div ref={bottom} />
      </div>

      <form
        onSubmit={(ev) => {
          ev.preventDefault();
          send(input);
        }}
        className="flex items-end gap-2"
      >
        <label className="sr-only" htmlFor="finny-chat-input">
          Votre question
        </label>
        <textarea
          id="finny-chat-input"
          value={input}
          onChange={(ev) => setInput(ev.target.value)}
          onKeyDown={(ev) => {
            if (ev.key === "Enter" && !ev.shiftKey) {
              ev.preventDefault();
              send(input);
            }
          }}
          rows={2}
          maxLength={2000}
          placeholder={placeholder}
          className="min-h-11 flex-1 resize-none rounded-2xl bg-surface px-4 py-2.5 text-sm placeholder:text-muted focus:outline-none focus:ring-2 focus:ring-burgundy/40"
        />
        <VoiceButton
          disabled={busy}
          onText={(text) => setInput((prev) => (prev.trim() ? `${prev.trim()} ${text}` : text))}
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          aria-label="Envoyer"
          className="grid size-11 shrink-0 place-items-center rounded-full bg-burgundy text-white transition-colors hover:bg-deep-red disabled:opacity-40"
        >
          <Send className="size-4" />
        </button>
      </form>
      <p className="text-[11px] text-muted">
        🎤 Le texte dicté est placé dans la zone de saisie pour être relu avant envoi. Contenu éducatif, pas un conseil en investissement. Finny n&apos;exécute aucune transaction réelle. Les analyses
        approfondies consomment le quota gratuit : environ une par minute.
      </p>
    </div>
  );
}
