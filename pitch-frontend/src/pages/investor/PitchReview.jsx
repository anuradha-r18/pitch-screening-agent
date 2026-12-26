import { ArrowLeft, CalendarPlus, Check, Clock, ExternalLink, FileText, Fingerprint, Mail, ThumbsDown, ThumbsUp, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { downloadDocument, investorApi } from "../../api/pitch";
import { CategoryBreakdown, Insights, ScoreOverview, SectionCoverage, Transcript, Verification } from "../../components/Report";
import { Alert, Badge, BulletList, Button, Card, CardHeader, EmptyState, Field, fmtDate, MATCH_STATUS, Modal, PageLoader, StatusBadge, Tabs, timeLeft } from "../../components/ui";

const BAND = { low: ["Low", "zinc"], moderate: ["Moderate", "blue"], high: ["High", "amber"], very_high: ["Very high", "red"] };

function SimilarIdeas({ similar }) {
  if (!similar.length) return <EmptyState icon={Fingerprint} title="No similar ideas found" description="Nothing comparable has been submitted to the platform before." />;
  return (
    <div className="space-y-4">
      <Alert type="info">Similarity is not plagiarism or a reason to reject. Earlier pitches are anonymised; only their outcome is shown.</Alert>
      {similar.map((s, i) => {
        const [bl, bt] = BAND[s.band] || [s.band, "zinc"];
        const c = s.comparison || {};
        const e = s.earlier_pitch || {};
        return (
          <Card key={i}>
            <CardHeader title={`Similar idea #${i + 1}`} subtitle={`${e.industry || "—"} · ${e.stage || "—"} · submitted ${fmtDate(e.submitted_at, { time: false })}`}
              action={<div className="text-right"><div className="text-2xl font-semibold tabular-nums">{Math.round(s.similarity_score)}</div><Badge tone={bt}>{bl} similarity</Badge></div>} />
            <div className="space-y-4 p-5">
              <div className="flex flex-wrap gap-2 text-xs">
                <Badge tone={e.qualified ? "green" : "zinc"}>{e.qualified ? `Earlier pitch qualified (${e.score})` : `Earlier pitch not qualified${e.score ? ` (${e.score})` : ""}`}</Badge>
                <Badge tone={e.investor_interest ? "green" : "zinc"}>{e.investor_interest ? "Received investor interest" : "No investor interest recorded"}</Badge>
                {s.classification && <Badge tone="violet">{s.classification.replaceAll("_", " ")}</Badge>}
              </div>
              {c.summary && <p className="text-sm leading-relaxed text-zinc-700">{c.summary}</p>}
              {c.facet_scores && (
                <div className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
                  {Object.entries(c.facet_scores).map(([k, v]) => (
                    <div key={k} className="flex items-center gap-3 text-xs">
                      <span className="w-36 shrink-0 capitalize text-zinc-600">{k.replaceAll("_", " ")}</span>
                      <div className="h-1.5 flex-1 rounded-full bg-cream-100"><div className="h-full rounded-full bg-brand-600" style={{ width: `${v}%` }} /></div>
                      <span className="w-7 text-right tabular-nums text-zinc-500">{v}</span>
                    </div>
                  ))}
                </div>
              )}
              <div className="grid gap-5 md:grid-cols-2">
                {[["Similarities", c.similarities], ["Solution differences", c.solution_differences], ["Business model differences", c.business_model_differences],
                  ["Target audience differences", c.target_audience_differences], ["Product feature differences", c.product_feature_differences],
                  ["Potential competitive advantages", c.potential_competitive_advantages], ["Areas of innovation", c.innovation_areas]].filter(([, v]) => v?.length).map(([t, v]) => (
                  <div key={t}><div className="eyebrow mb-2">{t}</div><BulletList items={v} /></div>
                ))}
              </div>
            </div>
          </Card>
        );
      })}
    </div>
  );
}

function Summary({ d }) {
  const s = d.report?.investor_summary || {};
  const rows = [["Problem", s.problem], ["Solution", s.solution], ["Market opportunity", s.market_opportunity], ["Business model", s.business_model], ["Funding requirements", s.funding_requirements || d.pitch.funding_ask]];
  return (
    <div className="space-y-6">
      <Card className="p-6">
        <div className="eyebrow">AI investor summary</div>
        <h2 className="mt-2 text-xl font-semibold tracking-tight">{s.headline}</h2>
        <p className="mt-3 leading-relaxed text-zinc-700">{s.business_overview}</p>
        <dl className="mt-6 grid gap-5 sm:grid-cols-2">
          {rows.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt className="eyebrow mb-1">{k}</dt><dd className="text-sm leading-relaxed text-zinc-700">{v}</dd></div>)}
        </dl>
        <div className="mt-6 grid gap-5 border-t border-cream-200 pt-5 sm:grid-cols-2">
          <div><div className="eyebrow mb-2 text-emerald-700">Key strengths</div><BulletList items={s.key_strengths} icon={Check} tone="text-emerald-500" /></div>
          <div><div className="eyebrow mb-2 text-red-700">Potential risks</div><BulletList items={s.potential_risks} icon={X} tone="text-red-400" /></div>
        </div>
      </Card>
      {d.report && <><ScoreOverview report={d.report} /><CategoryBreakdown report={d.report} /><Insights report={d.report} /></>}
    </div>
  );
}

function ScheduleModal({ open, onClose, pitchId, onDone }) {
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
  const tomorrow = new Date(Date.now() + 864e5);
  const [date, setDate] = useState(tomorrow.toISOString().slice(0, 10));
  const [time, setTime] = useState("11:00");
  const [duration, setDuration] = useState(30);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async () => {
    setBusy(true); setError("");
    try {
      const m = await investorApi.schedule(pitchId, { start: `${date}T${time}:00`, timezone: tz, duration_minutes: Number(duration), notes: notes || null });
      onDone(m);
    } catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };
  return (
    <Modal open={open} onClose={onClose} title="Schedule a meeting with the founder"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={submit} loading={busy} icon={CalendarPlus}>Schedule & send invites</Button></>}>
      <div className="space-y-4">
        {error && <Alert type="error">{error}</Alert>}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Date"><input type="date" className="input" value={date} min={new Date().toISOString().slice(0, 10)} onChange={(e) => setDate(e.target.value)} /></Field>
          <Field label="Time"><input type="time" className="input" value={time} onChange={(e) => setTime(e.target.value)} /></Field>
        </div>
        <Field label="Duration">
          <select className="input" value={duration} onChange={(e) => setDuration(e.target.value)}>{[15, 30, 45, 60, 90].map((m) => <option key={m} value={m}>{m} minutes</option>)}</select>
        </Field>
        <Field label="Message to founder" optional><textarea className="input min-h-[80px]" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Agenda, what to prepare…" /></Field>
        <p className="text-xs text-zinc-500">Times are in your timezone ({tz}). A video meeting link is generated automatically and calendar invites are emailed to you and the founder.</p>
      </div>
    </Modal>
  );
}

export default function PitchReview() {
  const { id } = useParams();
  const [d, setD] = useState(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("summary");
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [declineOpen, setDeclineOpen] = useState(false);
  const [note, setNote] = useState("");
  const [rating, setRating] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const load = useCallback(() => investorApi.review(id).then(setD).catch((e) => setError(errorMessage(e))), [id]);
  useEffect(() => { load(); }, [load]);

  if (error) return <Alert type="error">{error}</Alert>;
  if (!d) return <PageLoader />;

  const m = d.match;
  const decide = async (decision) => {
    setBusy(true);
    try {
      await investorApi.decide(id, { decision, note: note || null, ai_feedback_rating: rating || null });
      setNotice(decision === "accept" ? "Marked as interested. The founder has been notified — schedule a meeting when ready." : "Pitch declined. The founder has been notified politely.");
      setDeclineOpen(false); setNote("");
      await load();
    } catch (e) { setNotice(errorMessage(e)); }
    setBusy(false);
  };
  const canAct = m && !["declined", "meeting_scheduled"].includes(m.status);
  const nextMeeting = d.meetings.find((x) => x.status === "scheduled");

  return (
    <>
      <Link to="/investor" className="mb-4 inline-flex items-center gap-1 text-sm text-zinc-500 hover:text-ink"><ArrowLeft className="h-4 w-4" />Deal flow</Link>
      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">{d.pitch.startup.name}</h1>
            {m && <StatusBadge status={m.status} map={MATCH_STATUS} />}
            {m && ["forwarded", "viewed"].includes(m.status) && <Badge tone="amber"><Clock className="h-3 w-3" />{timeLeft(m.response_deadline)}</Badge>}
          </div>
          <p className="mt-1 text-sm text-zinc-500">
            {d.pitch.startup.industry} · {d.pitch.startup.stage} · Founder: {d.pitch.founder.name}
            {d.pitch.startup.website && <> · <a className="text-brand-600 hover:underline" href={d.pitch.startup.website} target="_blank" rel="noreferrer noopener">website</a></>}
            {d.pitch.founder.email && <> · <a className="inline-flex items-center gap-1 text-brand-600 hover:underline" href={`mailto:${d.pitch.founder.email}`}><Mail className="h-3 w-3" />{d.pitch.founder.email}</a></>}
          </p>
          {m?.match_reasons?.length > 0 && <div className="mt-2 flex flex-wrap gap-1.5">{m.match_reasons.map((r) => <Badge key={r} tone="brand">{r}</Badge>)}</div>}
        </div>
        {canAct && (
          <div className="flex flex-wrap gap-2">
            <Button variant="danger" icon={ThumbsDown} onClick={() => setDeclineOpen(true)}>Decline</Button>
            {m.status !== "accepted" && <Button variant="secondary" icon={ThumbsUp} onClick={() => decide("accept")} loading={busy}>Interested</Button>}
            <Button icon={CalendarPlus} onClick={() => setScheduleOpen(true)}>Schedule meeting</Button>
          </div>
        )}
      </div>
      {notice && <Alert type="success" className="mb-4">{notice}</Alert>}
      {m?.status === "no_response" && <Alert type="warning" className="mb-4">The response window has passed and the founder was told no meeting was scheduled. You can still respond if you're interested.</Alert>}
      {nextMeeting && (
        <Card className="mb-6 flex flex-wrap items-center justify-between gap-3 border-emerald-200 bg-emerald-50/50 px-5 py-4">
          <div className="text-sm"><span className="font-medium text-emerald-900">Meeting scheduled:</span> <span className="text-emerald-800">{fmtDate(nextMeeting.scheduled_start)} · {nextMeeting.duration_minutes} min</span></div>
          <a href={nextMeeting.meeting_url} target="_blank" rel="noreferrer noopener"><Button size="sm" variant="secondary" icon={ExternalLink}>Join meeting</Button></a>
        </Card>
      )}
      <p className="mb-4 text-xs text-zinc-500">AI scores are a screening aid. Meeting and investment decisions are always yours.</p>

      <div className="mb-5"><Tabs value={tab} onChange={setTab} tabs={[
        { value: "summary", label: "Summary & score" },
        { value: "verification", label: "Verification sources", count: d.findings.length },
        { value: "answers", label: "Founder answers", count: d.questions.length },
        { value: "similar", label: "Similar ideas", count: d.similar.length },
        { value: "pitch", label: "Pitch & deck" },
      ]} /></div>

      {tab === "summary" && <Summary d={d} />}
      {tab === "verification" && <Verification findings={d.findings} />}
      {tab === "answers" && <Transcript questions={d.questions} />}
      {tab === "similar" && <SimilarIdeas similar={d.similar} />}
      {tab === "pitch" && (
        <div className="space-y-6">
          {d.pitch.documents.length > 0 && (
            <Card><CardHeader title="Documents" />
              <ul className="divide-y divide-cream-200">{d.pitch.documents.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between px-5 py-3 text-sm">
                  <span className="flex items-center gap-2"><FileText className="h-4 w-4 text-zinc-400" />{doc.filename}</span>
                  <Button size="sm" variant="secondary" onClick={() => downloadDocument(d.pitch.id, doc)}>Download</Button>
                </li>))}
              </ul>
            </Card>
          )}
          <SectionCoverage analysis={d.analysis} />
          {d.pitch.pitch_text && <Card className="p-6"><div className="eyebrow mb-3">Written pitch</div><p className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-700">{d.pitch.pitch_text}</p></Card>}
          {d.pitch.extracted_text && <Card className="p-6"><div className="eyebrow mb-3">Text extracted from documents</div><p className="max-h-[480px] overflow-y-auto whitespace-pre-wrap text-sm leading-relaxed text-zinc-600">{d.pitch.extracted_text}</p></Card>}
        </div>
      )}

      <ScheduleModal open={scheduleOpen} onClose={() => setScheduleOpen(false)} pitchId={id}
        onDone={(mt) => { setScheduleOpen(false); setNotice(`Meeting scheduled for ${fmtDate(mt.scheduled_start)}. Invites with the video link were sent to you and the founder.`); load(); }} />
      <Modal open={declineOpen} onClose={() => setDeclineOpen(false)} title="Decline this pitch"
        footer={<><Button variant="secondary" onClick={() => setDeclineOpen(false)}>Cancel</Button><Button variant="danger" onClick={() => decide("decline")} loading={busy}>Decline pitch</Button></>}>
        <div className="space-y-4">
          <Field label="Note to the founder" optional hint="Shared with the founder. Constructive feedback is appreciated."><textarea className="input min-h-[90px]" value={note} onChange={(e) => setNote(e.target.value)} /></Field>
          <Field label="How accurate was the AI assessment?" optional hint="Helps calibrate future screening.">
            <div className="flex gap-1">{[1, 2, 3, 4, 5].map((n) => (
              <button key={n} type="button" onClick={() => setRating(n)} className={`h-8 w-8 rounded-md border text-sm ${rating >= n ? "border-brand-500 bg-brand-50 text-brand-700" : "border-cream-300 text-zinc-500"}`}>{n}</button>
            ))}</div>
          </Field>
        </div>
      </Modal>
    </>
  );
}
