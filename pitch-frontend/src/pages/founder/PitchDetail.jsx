import { ArrowLeft, CalendarDays, Check, ExternalLink, FileText, Fingerprint, Loader2, RefreshCw, Send, Sparkles, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { downloadDocument, founderApi } from "../../api/pitch";
import Interview from "../../components/Interview";
import { CategoryBreakdown, Insights, ScoreOverview, SectionCoverage, Transcript, Verification } from "../../components/Report";
import { Alert, Badge, Button, Card, CardHeader, cx, EmptyState, fmtDate, MATCH_STATUS, PageLoader, StatusBadge, Tabs, timeLeft } from "../../components/ui";

const PIPELINE = [
  ["submitted", "Queued"], ["validating", "Validating"], ["analyzing", "Analyzing pitch"], ["interview", "Investor interview"],
  ["evaluating", "Research & scoring"], ["done", "Report ready"],
];

const isReading = (p) => p.status === "submitted" && p.documents.some((d) => d.reading?.status === "pending");

function ReadingNotice({ documents }) {
  const list = (r, nums) => `${r.unit}${nums.length > 1 ? "s" : ""} ${nums.join(", ")}`;
  const notes = documents.filter((d) => d.reading && (d.reading.missed.length || d.reading.skipped.length));
  if (!notes.length) return null;
  return (
    <Alert type="warning" className="mb-4" title="Some of your document wasn't read">
      {notes.map(({ id, filename, reading: r }) => (
        <div key={id}>
          {filename}:{r.missed.length > 0 && ` we couldn't read ${list(r, r.missed)}.`}
          {r.skipped.length > 0 && ` Pictures on ${list(r, r.skipped)} were over our reading limit.`}
        </div>
      ))}
      <div className="mt-1">Cover anything important from there in your interview answers.</div>
    </Alert>
  );
}

function Progress({ status, reading }) {
  const idx = status === "qualified" || status === "needs_improvement" ? 5 : PIPELINE.findIndex(([s]) => s === status);
  return (
    <ol className="grid grid-cols-3 gap-y-3 sm:grid-cols-6">
      {PIPELINE.map(([key, label], i) => (
        <li key={key} className="flex flex-col items-center gap-1.5 text-center">
          <div className={cx("flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold",
            i < idx ? "bg-brand-600 text-white" : i === idx ? "bg-brand-50 text-brand-700 ring-2 ring-brand-300" : "bg-cream-100 text-zinc-400")}>
            {i < idx ? <Check className="h-3.5 w-3.5" /> : i === idx && key !== "interview" && key !== "done" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : i + 1}
          </div>
          <span className={cx("text-xs", i === idx ? "font-medium text-ink" : "text-zinc-500")}>{reading && key === "submitted" ? "Reading slides" : label}</span>
        </li>
      ))}
    </ol>
  );
}

function Processing({ p }) {
  const msgs = {
    submitted: "Your pitch is queued for screening.",
    validating: "Checking that your submission is a genuine, relevant startup pitch.",
    analyzing: "Reading your entire pitch and analysing all 13 investor criteria, then preparing interview questions.",
    evaluating: "Fact-checking your claims on the web, researching competitors and scoring against our rubric. This usually takes 1–3 minutes.",
  };
  const reading = isReading(p);
  return (
    <Card className="p-8 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-brand-50"><Sparkles className="h-5 w-5 animate-pulse text-brand-600" /></div>
      <h3 className="mt-4 text-lg font-semibold">{reading ? "Reading your slides" : msgs[p.status]?.split(".")[0] || "Processing"}…</h3>
      <p className="mx-auto mt-2 max-w-md text-sm text-zinc-600">{p.status_detail || msgs[p.status]}</p>
      {reading && <p className="mx-auto mt-1 max-w-md text-sm text-zinc-500">Your deck contains pictures of text, so our AI is reading it page by page. This usually takes under a minute.</p>}
      <p className="mt-4 text-xs text-zinc-400">You can leave this page — we'll email you when your report is ready.</p>
    </Card>
  );
}

function Investors({ p, onRematch, rematching }) {
  if (p.status !== "qualified" && !p.investor_matches.length) {
    return <EmptyState icon={Users} title="Not shared with investors" description="Only pitches scoring at or above the qualification threshold are forwarded to investors." />;
  }
  return (
    <div className="space-y-4">
      {p.can_rematch && (
        <Alert type="info" title="Submit to more investors">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>Your pitch remains qualified. You can ask us to match it with additional investors.</span>
            <Button size="sm" icon={Send} onClick={onRematch} loading={rematching}>Find more investors</Button>
          </div>
        </Alert>
      )}
      {p.investor_matches.length === 0 ? (
        <EmptyState icon={Users} title="Matching investors…" description="We're looking for investors whose sector, stage and thesis fit your startup." />
      ) : (
        <Card>
          <CardHeader title="Investor responses" subtitle="Each investor has a fixed response window. No response is not a rejection." />
          <ul className="divide-y divide-cream-200">
            {p.investor_matches.map((m) => (
              <li key={m.id} className="px-5 py-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="font-medium text-ink">{m.investor_name}{m.firm_name && <span className="font-normal text-zinc-500"> · {m.firm_name}</span>}</div>
                    <div className="text-xs text-zinc-500">Forwarded {fmtDate(m.forwarded_at)}{["forwarded", "viewed"].includes(m.status) && ` · ${timeLeft(m.response_deadline)}`}</div>
                  </div>
                  <StatusBadge status={m.status} map={MATCH_STATUS} />
                </div>
                {m.status === "no_response" && <p className="mt-2 text-sm text-amber-800">The investor did not respond within the window, so no meeting was scheduled. This is not a rejection.</p>}
                {m.status === "declined" && m.decline_reason && <p className="mt-2 text-sm text-zinc-600">Note from investor: “{m.decline_reason}”</p>}
                {m.meetings.filter((x) => x.status === "scheduled").map((x) => (
                  <div key={x.id} className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm">
                    <span className="flex items-center gap-2 text-emerald-900"><CalendarDays className="h-4 w-4" />{fmtDate(x.scheduled_start)} · {x.duration_minutes} min</span>
                    <a href={x.meeting_url} target="_blank" rel="noreferrer noopener" className="inline-flex items-center gap-1 font-medium text-emerald-800 hover:underline">Join meeting <ExternalLink className="h-3.5 w-3.5" /></a>
                  </div>
                ))}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

export default function PitchDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const [p, setP] = useState(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("overview");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(() => founderApi.get(id).then(setP).catch((e) => setError(errorMessage(e))), [id]);
  useEffect(() => { setP(null); load(); }, [load]);
  useEffect(() => {
    if (!p) return;
    const live = ["submitted", "validating", "analyzing", "evaluating"].includes(p.status) || (p.status === "qualified" && p.investor_matches.some((m) => ["forwarded", "viewed"].includes(m.status)));
    if (!live) return;
    const t = setInterval(load, ["evaluating", "submitted", "validating", "analyzing"].includes(p.status) ? 3000 : 15000);
    return () => clearInterval(t);
  }, [p, load]);

  if (error) return <Alert type="error">{error}</Alert>;
  if (!p) return <PageLoader />;

  const retry = async () => { setBusy(true); try { await founderApi.retry(p.id); await load(); } catch (e) { setError(errorMessage(e)); } setBusy(false); };
  const rematch = async () => { setBusy(true); try { const r = await founderApi.rematch(p.id); setNotice(r.message); setTimeout(load, 4000); } catch (e) { setNotice(errorMessage(e)); } setBusy(false); };
  const hasReport = !!p.report;
  const canResubmit = ["needs_improvement", "invalid", "qualified", "failed"].includes(p.status) && !p.newer_version;

  return (
    <>
      <Link to="/founder" className="mb-4 inline-flex items-center gap-1 text-sm text-zinc-500 hover:text-ink"><ArrowLeft className="h-4 w-4" />All pitches</Link>
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{p.startup.name}</h1>
            <StatusBadge status={p.status} />
            {p.versions.length > 1 && (
              <select className="rounded-md border border-cream-300 bg-white px-2 py-1 text-xs" value={p.id} onChange={(e) => nav(`/founder/pitches/${e.target.value}`)}>
                {p.versions.map((v) => <option key={v.id} value={v.id}>Version {v.version}{v.final_score != null ? ` · ${v.final_score}` : ""}</option>)}
              </select>
            )}
          </div>
          <p className="mt-1 text-sm text-zinc-500">{p.startup.industry} · {p.startup.stage} · submitted {fmtDate(p.created_at)}</p>
        </div>
        {canResubmit && <Link to={`/founder/pitches/${p.id}/resubmit`}><Button variant={p.status === "qualified" ? "secondary" : "primary"} icon={RefreshCw}>Update & resubmit</Button></Link>}
      </div>

      {p.newer_version && <Alert type="info" className="mb-4">A newer version exists. <Link className="font-medium underline" to={`/founder/pitches/${p.newer_version.id}`}>Open version {p.newer_version.version}</Link></Alert>}
      {notice && <Alert type="success" className="mb-4">{notice}</Alert>}

      {!["invalid", "failed", "superseded"].includes(p.status) && <Card className="mb-6 px-5 py-5"><Progress status={p.status} reading={isReading(p)} /></Card>}

      {["interview", "evaluating", "needs_improvement", "qualified"].includes(p.status) && <ReadingNotice documents={p.documents} />}
      {["submitted", "validating", "analyzing", "evaluating"].includes(p.status) && <Processing p={p} />}

      {p.status === "invalid" && (
        <Alert type="error" title="This submission couldn't be screened">
          {p.status_detail || p.validation?.reason} Please submit a genuine startup pitch describing your product, customers and business.
        </Alert>
      )}
      {p.status === "failed" && (
        <Alert type="error" title={p.can_retry ? "Processing didn't finish" : "We couldn't read your document"}>
          <div className="flex flex-wrap items-center justify-between gap-3"><span>{p.error_message}</span>{p.can_retry && <Button size="sm" variant="secondary" icon={RefreshCw} onClick={retry} loading={busy}>Retry processing</Button>}</div>
        </Alert>
      )}

      {p.status === "interview" && (
        <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
          <Interview pitchId={p.id} onCompleted={load} />
          <div className="space-y-4">
            {p.similarity?.count > 0 && ["high", "very_high"].includes(p.similarity.highest_band) && (
              <Alert type="warning" title="Similar ideas exist">We've seen similar startup ideas before. That's normal — we'll ask how you're different. Similarity is never a reason for rejection on its own.</Alert>
            )}
            <SectionCoverage analysis={p.analysis} />
          </div>
        </div>
      )}

      {hasReport && (
        <>
          {p.status === "needs_improvement" && (
            <Alert type="warning" className="mb-4" title="Needs improvement — not a rejection">
              Your pitch scored below the {Number(p.report.threshold).toFixed(1)}/10 threshold. Work through the recommendations below, then update and resubmit — every version is evaluated fresh.
            </Alert>
          )}
          <div className="mb-5"><Tabs value={tab} onChange={setTab} tabs={[
            { value: "overview", label: "Evaluation" },
            { value: "verification", label: "Verification", count: p.findings.filter((f) => f.kind === "claim").length },
            { value: "coverage", label: "Pitch coverage" },
            { value: "interview", label: "Interview", count: p.questions.length },
            { value: "investors", label: "Investors", count: p.investor_matches.length },
          ]} /></div>
          {tab === "overview" && <div className="space-y-6"><ScoreOverview report={p.report} /><CategoryBreakdown report={p.report} /><Insights report={p.report} /></div>}
          {tab === "verification" && <Verification findings={p.findings} />}
          {tab === "coverage" && <SectionCoverage analysis={p.analysis} />}
          {tab === "interview" && <Transcript questions={p.questions} />}
          {tab === "investors" && <Investors p={p} onRematch={rematch} rematching={busy} />}
        </>
      )}

      {(p.documents.length > 0 || p.similarity?.count > 0) && hasReport && tab === "overview" && (
        <div className="mt-6 flex flex-wrap gap-3 text-sm">
          {p.documents.map((d) => (
            <button key={d.id} onClick={() => downloadDocument(p.id, d)} className="inline-flex items-center gap-1.5 rounded-lg border border-cream-300 bg-white px-3 py-1.5 text-zinc-600 hover:bg-cream-100"><FileText className="h-4 w-4" />{d.filename}</button>
          ))}
          {p.similarity?.count > 0 && <Badge tone="violet"><Fingerprint className="h-3 w-3" />{p.similarity.count} similar idea{p.similarity.count > 1 ? "s" : ""} in our database</Badge>}
        </div>
      )}
    </>
  );
}
