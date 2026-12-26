import { ArrowUpRight, Briefcase, CalendarDays, Clock, Fingerprint, Gauge, HeartHandshake, Inbox, UserCog } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { investorApi } from "../../api/pitch";
import { Alert, Badge, Button, EmptyState, StatCard, fmtDate, MATCH_STATUS, PageHeader, PageLoader, scoreTone, StatusBadge, Tabs, timeLeft } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";

const FILTERS = [
  { value: "awaiting", label: "Needs response", match: ["forwarded", "viewed"] },
  { value: "interested", label: "Interested", match: ["accepted", "meeting_scheduled"] },
  { value: "closed", label: "Declined / expired", match: ["declined", "no_response"] },
  { value: "all", label: "All" },
];

export default function InvestorDashboard() {
  const { user } = useAuth();
  const [deals, setDeals] = useState(null);
  const [stats, setStats] = useState(null);
  const [filter, setFilter] = useState("awaiting");
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    const load = () => Promise.all([investorApi.pitches(), investorApi.stats()])
      .then(([d, s]) => { if (alive) { setDeals(d); setStats(s); } })
      .catch((e) => alive && setError(errorMessage(e)));
    load();
    const t = setInterval(load, 20000);
    return () => { alive = false; clearInterval(t); };
  }, []);

  if (error) return <Alert type="error">{error}</Alert>;
  if (!deals) return <PageLoader />;

  const profile = user.investor_profile;
  const incomplete = !profile?.sectors?.length || !profile?.stages?.length;
  const f = FILTERS.find((x) => x.value === filter);
  const shown = f.match ? deals.filter((d) => f.match.includes(d.status)) : deals;

  return (
    <>
      <PageHeader eyebrow={profile?.firm_name || "Investor"} title="Deal flow" subtitle="Pitches that passed AI screening and match your investment profile." />
      {incomplete && (
        <Alert type="warning" className="mb-6" title="Complete your investment profile">
          <div className="flex flex-wrap items-center justify-between gap-3"><span>Add sectors, stages and your thesis so we can match relevant pitches to you.</span><Link to="/investor/profile"><Button size="sm" icon={UserCog}>Set up profile</Button></Link></div>
        </Alert>
      )}
      <div className="mb-6 grid grid-cols-2 gap-4 xl:grid-cols-4">
        <StatCard label="Needs response" value={stats.awaiting_response} icon={Inbox} tone="amber" hint="Within the response window" />
        <StatCard label="Interested" value={stats.accepted} icon={HeartHandshake} tone="green" />
        <StatCard label="Upcoming meetings" value={stats.upcoming_meetings} icon={CalendarDays} tone="sky" />
        <StatCard label="Avg. AI score" value={stats.average_score ?? "—"} decimals={1} icon={Gauge} tone="lime" hint="Across your deal flow" />
      </div>
      <div className="mb-4"><Tabs value={filter} onChange={setFilter} tabs={FILTERS.map((x) => ({ ...x, count: x.match ? deals.filter((d) => x.match.includes(d.status)).length : deals.length }))} /></div>
      {shown.length === 0 ? (
        <EmptyState icon={filter === "awaiting" ? Inbox : Briefcase} title={filter === "awaiting" ? "You're all caught up" : "Nothing here yet"}
          description={deals.length ? "No pitches in this view." : "When a pitch qualifies and matches your profile, it will appear here and you'll get an email."} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {shown.map((d) => (
            <Link key={d.match_id} to={`/investor/pitches/${d.pitch_id}`} className="card card-hover group relative flex flex-col overflow-hidden p-5">
                            <div className="flex items-start justify-between gap-3">
                <div className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-ink bg-sky text-sm font-bold text-ink">{d.startup.name.slice(0, 1).toUpperCase()}</span>
                  <div className="min-w-0">
                  <div className="flex items-center gap-1 font-semibold text-ink">{d.startup.name}<ArrowUpRight className="h-3.5 w-3.5 text-zinc-300 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-ink" /></div>
                  <div className="truncate text-xs text-zinc-500">{d.startup.industry} · {d.startup.stage} · {d.founder_name}</div>
                  </div>
                </div>
                <div className="text-right">
                  <div className={`font-display text-2xl font-bold tabular-nums ${scoreTone(d.score)}`}>{d.score?.toFixed(1)}</div>
                  <div className="text-[11px] text-zinc-400">AI score</div>
                </div>
              </div>
              <p className="mt-3 line-clamp-2 flex-1 text-sm text-zinc-600">{d.headline}</p>
              <div className="mt-4 flex flex-wrap items-center gap-2">
                <StatusBadge status={d.status} map={MATCH_STATUS} />
                {["forwarded", "viewed"].includes(d.status) && <Badge tone="amber"><Clock className="h-3 w-3" />{timeLeft(d.response_deadline)}</Badge>}
                {d.similar_count > 0 && <Badge tone="violet"><Fingerprint className="h-3 w-3" />{d.similar_count} similar</Badge>}
                {d.match_reasons?.slice(0, 2).map((r) => <Badge key={r}>{r}</Badge>)}
              </div>
              <div className="mt-3 text-xs text-zinc-400">Received {fmtDate(d.forwarded_at)}</div>
            </Link>
          ))}
        </div>
      )}
    </>
  );
}
