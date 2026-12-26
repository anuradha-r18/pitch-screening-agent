import { useEffect, useState } from "react";
import { errorMessage } from "../../api/client";
import { adminApi } from "../../api/pitch";
import { Alert, Button, Card, CardHeader, Field, PageHeader, PageLoader } from "../../components/ui";

export default function Admin() {
  const [settings, setSettings] = useState(null);
  const [stats, setStats] = useState(null);
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = () => Promise.all([adminApi.settings(), adminApi.stats()]).then(([s, st]) => { setSettings(s); setStats(st); }).catch((e) => setMsg({ type: "error", text: errorMessage(e) }));
  useEffect(() => { load(); }, []);
  if (!settings) return msg ? <Alert type="error">{msg.text}</Alert> : <PageLoader />;

  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      setSettings(await adminApi.saveSettings({ qualification_threshold: Number(settings.qualification_threshold), investor_response_hours: Number(settings.investor_response_hours), match_top_n: Number(settings.match_top_n) }));
      setMsg({ type: "success", text: "Settings saved. They apply to new evaluations and forwards." });
    } catch (e) { setMsg({ type: "error", text: errorMessage(e) }); }
    setBusy(false);
  };
  const sweep = async () => { const r = await adminApi.runTimeouts(); setMsg({ type: "info", text: `Timeout sweep complete: ${r.marked_no_response} forward(s) marked as no response.` }); load(); };

  const Stat = ({ title, data }) => (
    <Card><CardHeader title={title} />
      <ul className="divide-y divide-cream-200 text-sm">{Object.entries(data || {}).map(([k, v]) => <li key={k} className="flex justify-between px-5 py-2.5"><span className="capitalize text-zinc-600">{k.replaceAll("_", " ")}</span><span className="font-medium tabular-nums">{v}</span></li>)}</ul>
    </Card>
  );

  return (
    <>
      <PageHeader eyebrow="Admin" title="Platform settings" subtitle="Configure qualification rules and monitor platform health." />
      {msg && <Alert type={msg.type} className="mb-4">{msg.text}</Alert>}
      <Card className="mb-6 p-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label="Qualification threshold (/10)"><input type="number" step="0.1" min="0" max="10" className="input" value={settings.qualification_threshold} onChange={(e) => setSettings({ ...settings, qualification_threshold: e.target.value })} /></Field>
          <Field label="Investor response window (hours)"><input type="number" step="0.5" min="0.01" className="input" value={settings.investor_response_hours} onChange={(e) => setSettings({ ...settings, investor_response_hours: e.target.value })} /></Field>
          <Field label="Investors per qualified pitch"><input type="number" min="1" max="20" className="input" value={settings.match_top_n} onChange={(e) => setSettings({ ...settings, match_top_n: e.target.value })} /></Field>
        </div>
        <div className="mt-5 flex justify-end gap-2"><Button variant="secondary" onClick={sweep}>Run timeout sweep now</Button><Button onClick={save} loading={busy}>Save settings</Button></div>
      </Card>
      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        <Stat title="Pitches by status" data={stats?.pitches_by_status} />
        <Stat title="Users by role" data={stats?.users_by_role} />
        <Stat title="Background jobs" data={stats?.jobs_by_status} />
        <Stat title="Emails" data={stats?.emails_by_status} />
      </div>
    </>
  );
}
