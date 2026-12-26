import { CalendarDays, ExternalLink, Video } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { meetingsApi } from "../api/pitch";
import { Alert, Badge, Button, Card, EmptyState, fmtDate, PageHeader, PageLoader } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function Meetings() {
  const { user } = useAuth();
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");
  const load = () => meetingsApi.list().then(setItems).catch((e) => setError(errorMessage(e)));
  useEffect(() => { load(); }, []);

  if (error) return <Alert type="error">{error}</Alert>;
  if (!items) return <PageLoader />;
  const now = new Date();
  const upcoming = items.filter((m) => m.status === "scheduled" && new Date(m.scheduled_start) >= now).sort((a, b) => new Date(a.scheduled_start) - new Date(b.scheduled_start));
  const past = items.filter((m) => !upcoming.includes(m));
  const isInvestor = user.role === "investor";

  const cancel = async (m) => {
    if (!window.confirm("Cancel this meeting? The other party should be informed directly.")) return;
    try { await meetingsApi.cancel(m.id); load(); } catch (e) { setError(errorMessage(e)); }
  };

  const Row = ({ m }) => {
    const d = new Date(m.scheduled_start);
    return (
      <li className="flex flex-col gap-4 px-5 py-4 sm:flex-row sm:items-center">
        <div className="flex w-16 shrink-0 flex-col items-center rounded-lg border border-cream-300 bg-cream py-1.5">
          <span className="text-[11px] font-medium uppercase text-brand-600">{d.toLocaleString(undefined, { month: "short" })}</span>
          <span className="text-xl font-semibold leading-none">{d.getDate()}</span>
        </div>
        <div className="min-w-0 flex-1">
          <div className="font-medium text-ink">{m.startup_name} <span className="font-normal text-zinc-500">with {isInvestor ? m.founder_name : `${m.investor_name}${m.firm_name ? ` (${m.firm_name})` : ""}`}</span></div>
          <div className="text-sm text-zinc-500">{fmtDate(m.scheduled_start)} · {m.duration_minutes} min</div>
          {m.notes && <div className="mt-1 text-sm text-zinc-600">“{m.notes}”</div>}
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={m.status === "scheduled" ? "green" : "zinc"} dot>{m.status}</Badge>
          {m.status === "scheduled" && <a href={m.meeting_url} target="_blank" rel="noreferrer noopener"><Button size="sm" icon={Video}>Join</Button></a>}
          {m.status === "scheduled" && <Button size="sm" variant="ghost" onClick={() => cancel(m)}>Cancel</Button>}
          <Link to={isInvestor ? `/investor/pitches/${m.pitch_id}` : `/founder/pitches/${m.pitch_id}`} className="rounded-md p-1.5 text-zinc-400 hover:bg-cream-100 hover:text-zinc-700"><ExternalLink className="h-4 w-4" /></Link>
        </div>
      </li>
    );
  };

  return (
    <>
      <PageHeader title="Meetings" subtitle={isInvestor ? "Founder meetings you've scheduled." : "Meetings investors have scheduled with you."} />
      {items.length === 0 ? (
        <EmptyState icon={CalendarDays} title="No meetings yet" description={isInvestor ? "Schedule a meeting from any pitch in your deal flow." : "When an investor schedules a meeting, it will appear here with the video link."} />
      ) : (
        <div className="space-y-6">
          <Card><div className="border-b border-cream-200 px-5 py-3 text-sm font-semibold">Upcoming</div>
            {upcoming.length ? <ul className="divide-y divide-cream-200">{upcoming.map((m) => <Row key={m.id} m={m} />)}</ul> : <p className="px-5 py-6 text-sm text-zinc-500">No upcoming meetings.</p>}
          </Card>
          {past.length > 0 && <Card><div className="border-b border-cream-200 px-5 py-3 text-sm font-semibold">Past & cancelled</div><ul className="divide-y divide-cream-200">{past.map((m) => <Row key={m.id} m={m} />)}</ul></Card>}
        </div>
      )}
    </>
  );
}
