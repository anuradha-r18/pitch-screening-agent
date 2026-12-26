import { ArrowUp, Bot, CheckCircle2, CornerDownRight, SkipForward, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { errorMessage } from "../api/client";
import { founderApi } from "../api/pitch";
import { Alert, Badge, Button, Card, cx, Spinner } from "./ui";

const ASSESS = {
  sufficient: ["Clear, specific answer", "green"],
  unclear: ["Needs more detail", "amber"],
  evasive: ["Didn't address the question", "red"],
  contradictory: ["Possible contradiction", "red"],
  not_assessed: ["Recorded", "zinc"],
};

export default function Interview({ pitchId, onCompleted }) {
  const [state, setState] = useState(null);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lastFeedback, setLastFeedback] = useState(null);
  const bottom = useRef();

  useEffect(() => {
    founderApi.interview(pitchId).then(setState).catch((e) => setError(errorMessage(e)));
  }, [pitchId]);
  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [state, busy]);

  if (!state) return error ? <Alert type="error">{error}</Alert> : <div className="flex justify-center py-10"><Spinner /></div>;

  const q = state.next_question;
  const done = state.questions.filter((x) => x.status !== "pending");
  const progress = state.total ? Math.round((done.length / state.total) * 100) : 0;

  const send = async () => {
    if (!draft.trim() || !q) return;
    setBusy(true); setError("");
    try {
      const r = await founderApi.answer(pitchId, q.id, draft.trim());
      setState(r); setLastFeedback(r.feedback); setDraft("");
    } catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };
  const skip = async () => {
    setBusy(true); setError("");
    try { setState(await founderApi.skip(pitchId, q.id)); setLastFeedback(null); } catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };
  const complete = async () => {
    setBusy(true); setError("");
    try { await founderApi.completeInterview(pitchId); onCompleted?.(); } catch (e) { setError(errorMessage(e)); setBusy(false); }
  };

  return (
    <Card className="overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-cream-200 bg-lime-soft px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="rounded-lg bg-brand-600 p-2 text-white"><Bot className="h-4 w-4" /></div>
          <div>
            <h3 className="text-[15px] font-semibold">AI investor interview</h3>
            <p className="text-xs text-zinc-500">Questions are generated from your pitch. Be specific — numbers and evidence help.</p>
          </div>
        </div>
        <div className="hidden w-40 sm:block">
          <div className="mb-1 flex justify-between text-xs text-zinc-500"><span>{done.length}/{state.total}</span><span>{progress}%</span></div>
          <div className="h-1.5 rounded-full bg-cream-100"><div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${progress}%` }} /></div>
        </div>
      </div>

      <div className="max-h-[60vh] space-y-5 overflow-y-auto px-5 py-6">
        {done.map((x) => (
          <div key={x.id} className="space-y-2">
            <AIBubble q={x} />
            {x.answer ? (
              <div className="flex justify-end">
                <div className="max-w-[85%] rounded-3xl rounded-tr-md bg-brand-600 px-4 py-2.5 text-sm leading-relaxed text-white whitespace-pre-wrap">{x.answer.text}</div>
              </div>
            ) : <div className="text-right text-xs italic text-zinc-400">Skipped</div>}
            {x.answer && x.answer.assessment !== "not_assessed" && (
              <div className="flex justify-end">
                <Badge tone={(ASSESS[x.answer.assessment] || ["", "zinc"])[1]}>{(ASSESS[x.answer.assessment] || [x.answer.assessment])[0]}</Badge>
              </div>
            )}
          </div>
        ))}
        {q && <AIBubble q={q} current />}
        {busy && (
          <div className="flex items-center gap-2 text-sm text-zinc-500"><Spinner className="h-4 w-4" /> Reviewing your answer against your pitch…</div>
        )}
        {!q && !busy && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-5 text-center">
            <CheckCircle2 className="mx-auto h-6 w-6 text-emerald-600" />
            <p className="mt-2 font-medium text-emerald-900">Interview complete</p>
            <p className="mt-1 text-sm text-emerald-800">Next, we'll research your key claims, compare with the market and produce your evaluation report.</p>
            <Button className="mt-4" onClick={complete} loading={busy} icon={Sparkles}>Generate my evaluation</Button>
          </div>
        )}
        <div ref={bottom} />
      </div>

      {lastFeedback?.follow_up_added && q && (
        <div className="border-t border-amber-100 bg-amber-50 px-5 py-2.5 text-xs text-amber-900">
          The AI added a follow-up because your last answer {lastFeedback.assessment === "contradictory" ? "seemed to conflict with your pitch" : "needed more detail"}.{lastFeedback.notes ? ` ${lastFeedback.notes}` : ""}
        </div>
      )}
      {lastFeedback?.ai_unavailable && <div className="border-t border-cream-200 bg-cream px-5 py-2 text-xs text-zinc-500">Your answer was saved. Live assessment is temporarily unavailable; it will be reviewed during evaluation.</div>}
      {error && <div className="px-5 pb-3"><Alert type="error">{error}</Alert></div>}

      {q && (
        <div className="border-t border-cream-200 bg-cream/60 p-4">
          <div className="rounded-xl border border-cream-300 bg-white shadow-sm focus-within:border-brand-500 focus-within:ring-4 focus-within:ring-brand-500/10">
            <textarea value={draft} onChange={(e) => setDraft(e.target.value)} disabled={busy} rows={3} maxLength={5000}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) send(); }}
              placeholder="Type your answer… (⌘/Ctrl + Enter to send)" className="block w-full resize-none rounded-xl px-4 py-3 text-sm outline-none" />
            <div className="flex items-center justify-between px-3 pb-2.5">
              <button onClick={skip} disabled={busy} className="inline-flex items-center gap-1 text-xs text-zinc-500 hover:text-zinc-800 disabled:opacity-50"><SkipForward className="h-3.5 w-3.5" /> Skip (counts as missing info)</button>
              <Button size="sm" onClick={send} disabled={!draft.trim()} loading={busy}><ArrowUp className="h-4 w-4" />Send</Button>
            </div>
          </div>
        </div>
      )}
    </Card>
  );
}

function AIBubble({ q, current }) {
  return (
    <div className="flex gap-3">
      <div className={cx("mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full", current ? "bg-brand-600 text-white" : "bg-brand-50 text-brand-600")}><Bot className="h-3.5 w-3.5" /></div>
      <div className="max-w-[85%]">
        <div className="mb-1 flex flex-wrap items-center gap-2 text-xs text-zinc-500">
          {q.source === "followup" && <span className="inline-flex items-center gap-1 font-medium text-amber-700"><CornerDownRight className="h-3 w-3" />Follow-up</span>}
          {q.source === "similarity" && <Badge tone="violet">Differentiation</Badge>}
          <span className="capitalize">{q.category.replaceAll("_", " ")}</span>
        </div>
        <div className={cx("rounded-2xl rounded-tl-sm border px-4 py-2.5 text-sm leading-relaxed", current ? "border-brand-200 bg-white text-ink shadow-sm" : "border-cream-300 bg-cream text-zinc-700")}>{q.question}</div>
      </div>
    </div>
  );
}
