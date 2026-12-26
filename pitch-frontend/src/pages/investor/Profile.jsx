import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { founderApi, investorApi } from "../../api/pitch";
import { Alert, Button, Card, cx, Field, PageHeader, PageLoader } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";

function Chips({ options, value, onChange }) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((o) => {
        const on = value.includes(o);
        return (
          <button key={o} type="button" onClick={() => onChange(on ? value.filter((x) => x !== o) : [...value, o])}
            className={cx("rounded-full border px-3 py-1 text-sm transition", on ? "border-brand-500 bg-brand-50 text-brand-700" : "border-cream-300 bg-white text-zinc-600 hover:bg-cream-100")}>
            {o}
          </button>
        );
      })}
    </div>
  );
}

export default function InvestorProfile() {
  const { refresh } = useAuth();
  const [params] = useSearchParams();
  const [meta, setMeta] = useState(null);
  const [p, setP] = useState(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  useEffect(() => {
    Promise.all([founderApi.meta(), investorApi.profile()]).then(([m, prof]) => {
      setMeta(m);
      setP({ firm_name: "", title: "", sectors: [], stages: [], geographies: [], check_size_min: "", check_size_max: "", thesis: "", accepting_pitches: true, max_pitches_per_week: 20, ...prof });
    }).catch((e) => setMsg({ type: "error", text: errorMessage(e) }));
  }, []);

  if (!p || !meta) return msg ? <Alert type="error">{msg.text}</Alert> : <PageLoader />;
  const set = (k) => (e) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const body = { ...p, check_size_min: p.check_size_min === "" ? null : Number(p.check_size_min), check_size_max: p.check_size_max === "" ? null : Number(p.check_size_max),
        max_pitches_per_week: Number(p.max_pitches_per_week) || 20, geographies: typeof p.geographies === "string" ? p.geographies.split(",").map((s) => s.trim()).filter(Boolean) : p.geographies };
      setP({ ...p, ...(await investorApi.saveProfile(body)) });
      refresh();
      setMsg({ type: "success", text: "Profile saved. New qualified pitches will be matched against it." });
    } catch (e) { setMsg({ type: "error", text: errorMessage(e) }); }
    setBusy(false);
  };

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader eyebrow="Investor" title="Investment profile" subtitle="We use this to forward only relevant, qualified pitches to you." />
      {params.get("welcome") && !msg && <Alert type="info" className="mb-4" title="Welcome to PitchScreen">Tell us what you invest in so we can start matching qualified pitches to you.</Alert>}
      {msg && <Alert type={msg.type} className="mb-4">{msg.text}</Alert>}
      <Card className="space-y-6 p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Firm / fund"><input className="input" value={p.firm_name || ""} onChange={set("firm_name")} /></Field>
          <Field label="Title"><input className="input" value={p.title || ""} onChange={set("title")} placeholder="Partner, Angel…" /></Field>
        </div>
        <Field label="Sectors" hint="Leave empty to receive pitches from any sector."><Chips options={meta.industries} value={p.sectors} onChange={(v) => setP({ ...p, sectors: v })} /></Field>
        <Field label="Stages"><Chips options={meta.stages} value={p.stages} onChange={(v) => setP({ ...p, stages: v })} /></Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Minimum check (USD)" optional><input type="number" min="0" className="input" value={p.check_size_min ?? ""} onChange={set("check_size_min")} /></Field>
          <Field label="Maximum check (USD)" optional><input type="number" min="0" className="input" value={p.check_size_max ?? ""} onChange={set("check_size_max")} /></Field>
        </div>
        <Field label="Investment thesis" hint="Used for semantic matching — describe what excites you and what you avoid.">
          <textarea className="input min-h-[120px]" value={p.thesis || ""} onChange={set("thesis")} placeholder="We back B2B software founders building for SMBs in emerging markets…" />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Max pitches per week"><input type="number" min="1" max="500" className="input" value={p.max_pitches_per_week} onChange={set("max_pitches_per_week")} /></Field>
          <label className="flex items-center gap-3 self-end rounded-lg border border-cream-300 px-3 py-2.5 text-sm">
            <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={p.accepting_pitches} onChange={set("accepting_pitches")} /> Accepting new pitches
          </label>
        </div>
        <div className="flex justify-end"><Button onClick={save} loading={busy}>Save profile</Button></div>
      </Card>
    </div>
  );
}
