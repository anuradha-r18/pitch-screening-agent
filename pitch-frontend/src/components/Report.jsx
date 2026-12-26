import { AlertTriangle, CheckCircle2, ExternalLink, HelpCircle, Lightbulb, ShieldAlert, ThumbsDown, ThumbsUp, XCircle } from "lucide-react";
import { useState } from "react";
import { Badge, BulletList, Card, CardHeader, cx, EVIDENCE, ScoreBar, ScoreRing, StatusBadge } from "./ui";

const EVIDENCE_LABEL = {
  strong: ["Strong evidence", "green"],
  limited: ["Limited evidence", "amber"],
  missing: ["Information missing", "zinc"],
  negative: ["Negative evidence", "red"],
};

export function ScoreOverview({ report }) {
  const qualified = report.decision === "qualified";
  return (
    <Card className="p-6">
      <div className="flex flex-col gap-6 md:flex-row md:items-center">
        <ScoreRing score={report.overall_score} threshold={report.threshold} />
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={qualified ? "green" : "amber"} dot>{qualified ? "Qualified" : "Needs improvement"}</Badge>
            <span className="text-xs text-zinc-500">Qualification threshold {Number(report.threshold).toFixed(1)}/10</span>
          </div>
          <p className="mt-3 text-[15px] leading-relaxed text-zinc-800">{report.summary}</p>
          {report.score_explanation && (
            <p className="mt-3 rounded-lg bg-cream p-3 text-sm leading-relaxed text-zinc-600"><span className="font-medium text-ink">Why this score: </span>{report.score_explanation}</p>
          )}
        </div>
      </div>
    </Card>
  );
}

export function CategoryBreakdown({ report }) {
  const [open, setOpen] = useState(null);
  return (
    <Card>
      <CardHeader title="Score breakdown" subtitle="Nine weighted criteria. Click a row to see the reasoning." />
      <ul className="divide-y divide-cream-200">
        {report.categories.map((c) => {
          const [elabel, etone] = EVIDENCE_LABEL[c.evidence_status] || [c.evidence_status, "zinc"];
          const isOpen = open === c.key;
          return (
            <li key={c.key}>
              <button onClick={() => setOpen(isOpen ? null : c.key)} className="w-full px-5 py-3.5 text-left transition hover:bg-cream-100">
                <div className="flex items-center gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-ink">{c.label}</span>
                      <span className="text-xs text-zinc-400">{c.weight}%</span>
                      <Badge tone={etone}>{elabel}</Badge>
                    </div>
                    <div className="mt-2"><ScoreBar score={c.score} threshold={report.threshold} /></div>
                  </div>
                  <div className="w-12 text-right text-lg font-semibold tabular-nums">{c.score.toFixed(1)}</div>
                </div>
                {isOpen && <p className="mt-3 text-sm leading-relaxed text-zinc-600 animate-fade-in">{c.reasoning}<span className="mt-1 block text-xs text-zinc-400">Contributes {c.weighted_contribution} points to the overall score.</span></p>}
              </button>
            </li>
          );
        })}
      </ul>
    </Card>
  );
}

export function Insights({ report }) {
  const blocks = [
    ["Strengths", report.strengths, ThumbsUp, "text-emerald-500"],
    ["Weaknesses", report.weaknesses, ThumbsDown, "text-amber-500"],
    ["Missing information", report.missing_information, HelpCircle, "text-zinc-400"],
    ["Risk factors", report.risk_factors, ShieldAlert, "text-red-500"],
    ["Unsupported or contradicted claims", report.unsupported_claims, AlertTriangle, "text-amber-500"],
    ["Recommendations", report.recommendations, Lightbulb, "text-brand-500"],
  ];
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {blocks.map(([title, items, Icon, tone]) => (
        <Card key={title} className={cx("p-5", title === "Recommendations" && "md:col-span-2 border-brand-200 bg-brand-50/30")}>
          <h4 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ink"><Icon className={cx("h-4 w-4", tone)} />{title}</h4>
          <BulletList items={items} />
        </Card>
      ))}
    </div>
  );
}

const STATUS_ICON = { verified: CheckCircle2, partially_supported: CheckCircle2, unsupported: HelpCircle, contradicted: XCircle, unverifiable: HelpCircle };

export function Verification({ findings }) {
  const claims = findings.filter((f) => f.kind === "claim");
  const comps = findings.filter((f) => f.kind === "competitor");
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader title="Claim verification" subtitle="Key claims checked against live web sources. Missing evidence is not treated as negative evidence." />
        {claims.length === 0 ? <p className="px-5 py-6 text-sm text-zinc-500">No externally verifiable claims were identified.</p> : (
          <ul className="divide-y divide-cream-200">
            {claims.map((f) => {
              const Icon = STATUS_ICON[f.status] || HelpCircle;
              return (
                <li key={f.id} className="px-5 py-4">
                  <div className="flex items-start gap-3">
                    <Icon className={cx("mt-0.5 h-4 w-4 shrink-0", { verified: "text-emerald-500", partially_supported: "text-sky-500", unsupported: "text-amber-500", contradicted: "text-red-500" }[f.status] || "text-zinc-400")} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2"><span className="text-sm font-medium text-ink">{f.claim}</span><StatusBadge status={f.status} map={EVIDENCE} /></div>
                      <p className="mt-1 text-sm text-zinc-600">{f.explanation}</p>
                      {f.sources?.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-2">
                          {f.sources.map((s, i) => (
                            <a key={i} href={s.url} target="_blank" rel="noreferrer noopener" className="inline-flex max-w-xs items-center gap-1 truncate rounded-md border border-cream-300 bg-cream px-2 py-1 text-xs text-zinc-600 hover:border-brand-300 hover:text-brand-700">
                              <ExternalLink className="h-3 w-3 shrink-0" /><span className="truncate">{s.title || new URL(s.url).hostname}</span>
                            </a>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>
      {comps.length > 0 && (
        <Card>
          <CardHeader title="Competitors found by research" subtitle="Real companies identified from web sources." />
          <ul className="grid gap-px bg-cream-100 sm:grid-cols-2">
            {comps.map((c) => (
              <li key={c.id} className="bg-white px-5 py-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium">{c.claim}</span>
                  {c.sources?.[0] && <a href={c.sources[0].url} target="_blank" rel="noreferrer noopener" className="text-zinc-400 hover:text-brand-600"><ExternalLink className="h-3.5 w-3.5" /></a>}
                </div>
                <p className="mt-1 text-sm text-zinc-600">{c.explanation}</p>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

export function SectionCoverage({ analysis }) {
  if (!analysis) return null;
  const tone = { covered: "bg-emerald-500", partial: "bg-amber-400", missing: "bg-cream-300" };
  return (
    <Card>
      <CardHeader title="Pitch coverage" subtitle="How completely your pitch covers the 13 elements investors look for." />
      <ul className="divide-y divide-cream-200">
        {analysis.sections.map((s) => (
          <li key={s.key} className="flex gap-3 px-5 py-3">
            <span className={cx("mt-1.5 h-2 w-2 shrink-0 rounded-full", tone[s.status])} />
            <div className="min-w-0">
              <div className="flex items-center gap-2 text-sm font-medium text-ink">{s.label}<span className="text-xs font-normal capitalize text-zinc-400">{s.status}</span></div>
              <p className="text-sm text-zinc-600">{s.summary}</p>
            </div>
          </li>
        ))}
      </ul>
    </Card>
  );
}

const ASSESS = { sufficient: ["Clear answer", "green"], unclear: ["Unclear", "amber"], evasive: ["Evasive", "red"], contradictory: ["Contradiction", "red"], not_assessed: ["Not assessed", "zinc"] };

export function Transcript({ questions }) {
  return (
    <Card>
      <CardHeader title="Interview transcript" subtitle="Questions asked by the AI and the founder's answers, with assessments." />
      <ol className="divide-y divide-cream-200">
        {questions.map((q, i) => {
          const [al, at] = q.answer ? ASSESS[q.answer.assessment] || [q.answer.assessment, "zinc"] : ["Skipped", "zinc"];
          return (
            <li key={q.id} className={cx("px-5 py-4", q.source === "followup" && "bg-cream/60 pl-10")}>
              <div className="flex flex-wrap items-center gap-2 text-xs text-zinc-500">
                <span className="font-medium">{q.source === "followup" ? "Follow-up" : `Q${i + 1}`}</span>
                <span className="capitalize">· {q.category.replaceAll("_", " ")}</span>
                {q.source === "similarity" && <Badge tone="violet">Differentiation</Badge>}
                <Badge tone={at}>{al}</Badge>
              </div>
              <p className="mt-1.5 text-sm font-medium text-ink">{q.question}</p>
              <p className="mt-1.5 whitespace-pre-wrap text-sm text-zinc-700">{q.answer?.text || <span className="italic text-zinc-400">No answer provided</span>}</p>
              {q.answer?.contradiction && (
                <div className="mt-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800"><span className="font-semibold">Contradiction: </span>{q.answer.contradiction.detail}</div>
              )}
              {q.answer?.notes && q.answer.assessment !== "sufficient" && <p className="mt-1.5 text-xs text-zinc-500">AI note: {q.answer.notes}</p>}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
