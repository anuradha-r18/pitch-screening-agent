import { ArrowUpRight, Award, FilePlus2, Layers, Rocket, Trophy } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { founderApi } from "../../api/pitch";
import { Alert, Button, Card, cx, EmptyState, fmtDate, MATCH_STATUS, PageHeader, PageLoader, scoreTone, StatCard, StatusBadge } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";

// Rough position in the pipeline, used for the in-progress bar.
const PROGRESS = { submitted: 10, validating: 20, analyzing: 40, interview: 60, evaluating: 85 };

export default function FounderDashboard() {
  const { user } = useAuth();
  const [pitches, setPitches] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    const load = () => founderApi.list().then((d) => alive && setPitches(d)).catch((e) => alive && setError(errorMessage(e)));
    load();
    const t = setInterval(load, 8000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  if (error) return <Alert type="error">{error}</Alert>;
  if (!pitches) return <PageLoader />;

  const active = pitches.filter((p) => p.status !== "superseded");
  const qualified = active.filter((p) => p.status === "qualified").length;
  const best = Math.max(0, ...active.map((p) => p.final_score || 0));

  return (
    <>
      <PageHeader
        eyebrow={user.role === "admin" ? "Admin view" : "Founder"}
        title={user.role === "admin" ? "All pitches" : `Welcome, ${user.full_name.split(" ")[0]}`}
        subtitle="Track every submission, interview and investor response in one place."
        actions={<Link to="/founder/new"><Button icon={FilePlus2}>Submit a pitch</Button></Link>}
      />
      {active.length > 0 && (
        <div className="mb-6 grid gap-4 sm:grid-cols-3">
          <StatCard label="Submissions" value={active.length} icon={Layers} tone="brand" hint="Active pitches and versions" />
          <StatCard label="Qualified" value={qualified} icon={Award} tone="green" hint="Scored 7.0 or above" />
          <StatCard label="Best score" value={best ? best : "—"} decimals={1} icon={Trophy} tone="lime" hint="Out of 10" />
        </div>
      )}
      {pitches.length === 0 ? (
        <EmptyState icon={Rocket} title="No pitches yet" description="Submit your first pitch to get an investor-grade evaluation and reach matched investors."
          action={<Link to="/founder/new"><Button icon={FilePlus2}>Submit your pitch</Button></Link>} />
      ) : (
        <Card className="overflow-hidden">
          <div className="hidden grid-cols-[1.6fr_1fr_.6fr_1fr_.8fr] gap-4 border-b border-cream-200 bg-cream/70 px-5 py-3 text-xs font-semibold text-zinc-500 md:grid">
            <span>Startup</span><span>Status</span><span>Score</span><span>Investors</span><span>Submitted</span>
          </div>
          <ul className="divide-y divide-cream-200">
            {pitches.map((p) => (
              <li key={p.id}>
                <Link to={`/founder/pitches/${p.id}`} className="group grid gap-2 px-5 py-4 transition hover:bg-lime-soft/50 md:grid-cols-[1.6fr_1fr_.6fr_1fr_.8fr] md:items-center md:gap-4">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 font-medium text-ink">
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-ink bg-butter text-xs font-bold text-ink">{p.startup.name.slice(0, 1).toUpperCase()}</span>
                      {p.startup.name} <span className="text-xs font-normal text-zinc-400">v{p.version}</span>
                      <ArrowUpRight className="h-3.5 w-3.5 text-zinc-300 opacity-0 transition group-hover:opacity-100" />
                    </div>
                    <div className="truncate pl-10 text-sm text-zinc-500">{p.one_line_description || `${p.startup.industry} · ${p.startup.stage}`}</div>
                  </div>
                  <div>
                    <StatusBadge status={p.status} />
                    {PROGRESS[p.status] != null && (
                      <div className="mt-2 h-1 w-28 overflow-hidden rounded-full bg-cream-100">
                        <div className={cx("h-full rounded-full bg-brand-600 transition-all duration-700", p.status !== "interview" && "animate-pulse")} style={{ width: `${PROGRESS[p.status]}%` }} />
                      </div>
                    )}
                  </div>
                  <div className={`text-lg font-semibold tabular-nums ${scoreTone(p.final_score)}`}>{p.final_score != null ? p.final_score.toFixed(1) : "—"}</div>
                  <div className="flex flex-wrap gap-1">
                    {p.investor_statuses?.length ? p.investor_statuses.map((s, i) => <StatusBadge key={i} status={s} map={MATCH_STATUS} />) : <span className="text-sm text-zinc-400">—</span>}
                  </div>
                  <div className="text-sm text-zinc-500">{fmtDate(p.created_at, { time: false })}</div>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  );
}
