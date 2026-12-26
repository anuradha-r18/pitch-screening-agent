import { Building2, Check, FileText, FileUp, Lock, Trash2, UploadCloud } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../../api/client";
import { authApi, founderApi } from "../../api/pitch";
import { Alert, Button, Card, cx, Field, PageHeader, PageLoader } from "../../components/ui";
import { useAuth } from "../../context/AuthContext";

const MAX_MB = 15;

function Steps({ step }) {
  const items = ["Founder & startup", "Your pitch", "Review & submit"];
  return (
    <ol className="mb-6 flex items-center gap-2 text-sm">
      {items.map((label, i) => (
        <li key={label} className="flex items-center gap-2">
          <span className={cx("flex h-6 w-6 items-center justify-center rounded-full text-xs font-semibold",
            i < step ? "bg-brand-600 text-white" : i === step ? "bg-brand-50 text-brand-700 ring-1 ring-brand-300" : "bg-cream-100 text-zinc-400")}>
            {i < step ? <Check className="h-3.5 w-3.5" /> : i + 1}
          </span>
          <span className={cx("hidden sm:inline", i === step ? "font-medium text-ink" : "text-zinc-500")}>{label}</span>
          {i < items.length - 1 && <span className="mx-1 h-px w-8 bg-cream-300" />}
        </li>
      ))}
    </ol>
  );
}

export function FileDrop({ files, setFiles, accepted, setError }) {
  const ref = useRef();
  const [drag, setDrag] = useState(false);
  const add = (list) => {
    const next = [...files];
    for (const f of list) {
      const ext = "." + f.name.split(".").pop().toLowerCase();
      if (!accepted.includes(ext)) { setError(`${f.name}: unsupported type. Use ${accepted.join(", ")}.`); continue; }
      if (f.size > MAX_MB * 1024 * 1024) { setError(`${f.name} is larger than ${MAX_MB} MB.`); continue; }
      if (next.length >= 3) { setError("You can attach up to 3 documents."); break; }
      next.push(f);
    }
    setFiles(next);
  };
  return (
    <div>
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files); }}
        onClick={() => ref.current.click()}
        className={cx("flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition",
          drag ? "border-brand-500 bg-brand-50" : "border-cream-300 hover:border-zinc-300 hover:bg-cream-100")}
      >
        <div className="rounded-full bg-brand-50 p-3 text-brand-600"><UploadCloud className="h-5 w-5" /></div>
        <p className="mt-3 text-sm font-medium text-zinc-800">Drop your pitch deck or business plan here</p>
        <p className="mt-1 text-xs text-zinc-500">PDF, PPTX, DOCX or TXT · up to {MAX_MB} MB · max 3 files</p>
        <p className="mt-1 text-xs text-zinc-500">Canva exports and scanned decks work too. Our AI reads text inside images.</p>
        <input ref={ref} type="file" multiple accept={accepted.join(",")} className="hidden" onChange={(e) => { add(e.target.files); e.target.value = ""; }} />
      </div>
      {files.length > 0 && (
        <ul className="mt-3 space-y-2">
          {files.map((f, i) => (
            <li key={i} className="flex items-center justify-between rounded-lg border border-cream-300 bg-white px-3 py-2 text-sm">
              <span className="flex min-w-0 items-center gap-2"><FileText className="h-4 w-4 shrink-0 text-zinc-400" /><span className="truncate">{f.name}</span><span className="text-xs text-zinc-400">{(f.size / 1024 / 1024).toFixed(1)} MB</span></span>
              <button type="button" onClick={() => setFiles(files.filter((_, j) => j !== i))} className="rounded p-1 text-zinc-400 hover:bg-cream-100 hover:text-red-600"><Trash2 className="h-4 w-4" /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function NewPitch() {
  const { user, refresh } = useAuth();
  const nav = useNavigate();
  const { id: resubmitId } = useParams();
  const [meta, setMeta] = useState(null);
  const [prev, setPrev] = useState(null);
  const [step, setStep] = useState(0);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [files, setFiles] = useState([]);
  const [f, setF] = useState({
    full_name: user.full_name, phone: user.phone || "", startup_name: "", industry: "", stage: "", website: "", country: "",
    pitch_text: "", funding_ask: "", consent_to_learning: true,
  });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });

  useEffect(() => {
    founderApi.meta().then(setMeta).catch((e) => setError(errorMessage(e)));
    if (resubmitId) {
      founderApi.get(resubmitId).then((p) => {
        setPrev(p);
        setF((x) => ({ ...x, startup_name: p.startup.name, industry: p.startup.industry, stage: p.startup.stage, website: p.startup.website || "",
          pitch_text: p.pitch_text || "", funding_ask: p.funding_ask || "", consent_to_learning: p.consent_to_learning }));
        setStep(1);
      }).catch((e) => setError(errorMessage(e)));
    }
  }, [resubmitId]);

  const prevDocs = (prev?.documents || []).filter((d) => d.extracted_chars > 0);
  const hasPrevText = prevDocs.length > 0;

  if (!meta) return error ? <Alert type="error">{error}</Alert> : <PageLoader />;

  const next = async () => {
    setError("");
    if (step === 0) {
      if (!f.full_name.trim() || !f.startup_name.trim() || !f.industry || !f.stage) return setError("Please complete all required fields.");
      if (f.phone !== (user.phone || "") || f.full_name !== user.full_name) {
        try { await authApi.updateMe({ full_name: f.full_name, phone: f.phone || null }); refresh(); } catch (e) { return setError(errorMessage(e)); }
      }
    }
    if (step === 1) {
      const enough = f.pitch_text.trim().length >= 80 || files.length > 0 || hasPrevText;
      if (!enough) return setError("Write at least a short pitch (80+ characters) or upload a pitch document.");
    }
    setStep(step + 1);
  };

  const submit = async () => {
    setError("");
    setLoading(true);
    const fd = new FormData();
    fd.append("pitch_text", f.pitch_text);
    if (f.funding_ask) fd.append("funding_ask", f.funding_ask);
    fd.append("consent_to_learning", f.consent_to_learning ? "true" : "false");
    files.forEach((file) => fd.append("files", file));
    try {
      let res;
      if (prev) {
        if (f.stage !== prev.startup.stage) fd.append("stage", f.stage);
        res = await founderApi.resubmit(prev.id, fd);
      } else {
        ["startup_name", "industry", "stage", "website", "country"].forEach((k) => f[k] && fd.append(k, f[k]));
        res = await founderApi.submit(fd);
      }
      nav(`/founder/pitches/${res.id}`, { replace: true });
    } catch (e) {
      setError(errorMessage(e));
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader eyebrow={prev ? `Resubmission · version ${prev.version + 1}` : "New submission"} title={prev ? `Improve ${prev.startup.name}` : "Submit your pitch"}
        subtitle="Our AI reads your full pitch, interviews you and produces an investor-grade evaluation." />
      <Steps step={step} />
      {error && <Alert type="error" className="mb-4">{error}</Alert>}

      {step === 0 && (
        <Card className="p-6">
          <div className="mb-5 flex items-center gap-2 text-sm font-semibold"><Building2 className="h-4 w-4 text-zinc-400" /> Founder & startup details</div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name"><input className="input" value={f.full_name} onChange={set("full_name")} /></Field>
            <Field label="Email"><input className="input" value={user.email} disabled /></Field>
            <Field label="Phone number"><input className="input" value={f.phone} onChange={set("phone")} placeholder="+91 98765 43210" /></Field>
            <Field label="Startup name"><input className="input" value={f.startup_name} onChange={set("startup_name")} /></Field>
            <Field label="Industry">
              <select className="input" value={f.industry} onChange={set("industry")}>
                <option value="">Select industry…</option>
                {meta.industries.map((i) => <option key={i}>{i}</option>)}
              </select>
            </Field>
            <Field label="Stage">
              <select className="input" value={f.stage} onChange={set("stage")}>
                <option value="">Select stage…</option>
                {meta.stages.map((s) => <option key={s}>{s}</option>)}
              </select>
            </Field>
            <Field label="Website" optional><input className="input" value={f.website} onChange={set("website")} placeholder="yourstartup.com" /></Field>
            <Field label="Country" optional><input className="input" value={f.country} onChange={set("country")} placeholder="India" /></Field>
          </div>
        </Card>
      )}

      {step === 1 && (
        <Card className="p-6 space-y-5">
          <div className="flex items-center gap-2 text-sm font-semibold"><FileUp className="h-4 w-4 text-zinc-400" /> Pitch materials</div>
          <FileDrop files={files} setFiles={setFiles} accepted={meta.accepted_files} setError={setError} />
          {hasPrevText && files.length === 0 && (
            <Alert type="info">No new files attached — your previous documents ({prevDocs.map((d) => d.filename).join(", ")}) will be reused.</Alert>
          )}
          <Field label="Written pitch" optional hint="Describe the problem, solution, market, business model, traction, team and what you're raising. You can combine this with uploaded files.">
            <textarea className="input min-h-[220px] leading-relaxed" value={f.pitch_text} onChange={set("pitch_text")}
              placeholder="We're building… The problem is… Our customers are… We make money by… So far we have… Our team… We're raising…" />
            <div className="mt-1 text-right text-xs text-zinc-400">{f.pitch_text.length.toLocaleString()} characters</div>
          </Field>
          <Field label="Funding ask" optional><input className="input" value={f.funding_ask} onChange={set("funding_ask")} placeholder="e.g. USD 500,000 seed" /></Field>
        </Card>
      )}

      {step === 2 && (
        <Card className="p-6 space-y-5">
          <div className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
            {[["Startup", f.startup_name], ["Industry", f.industry], ["Stage", f.stage], ["Website", f.website || "—"], ["Funding ask", f.funding_ask || "—"],
              ["Documents", files.length ? files.map((x) => x.name).join(", ") : hasPrevText ? "Previous documents" : "None"],
              ["Written pitch", f.pitch_text ? `${f.pitch_text.length.toLocaleString()} characters` : "—"]].map(([k, v]) => (
              <div key={k}><div className="text-zinc-500">{k}</div><div className="font-medium text-ink break-words">{v}</div></div>
            ))}
          </div>
          <label className="flex cursor-pointer gap-3 rounded-lg border border-cream-300 bg-cream p-4 text-sm">
            <input type="checkbox" className="mt-0.5 h-4 w-4 accent-brand-600" checked={f.consent_to_learning} onChange={set("consent_to_learning")} />
            <span>
              <span className="font-medium text-ink">Help improve screening quality</span>
              <span className="mt-0.5 block text-zinc-600">Allow an anonymised summary of this pitch and its evaluation to be used as a reference when evaluating future pitches. Your deck, name and contact details are never shared with other founders.</span>
            </span>
          </label>
          <div className="flex items-start gap-2 text-xs text-zinc-500"><Lock className="mt-0.5 h-3.5 w-3.5" /> Your pitch is confidential. It is only shared with investors after it qualifies and is matched to them.</div>
        </Card>
      )}

      <div className="mt-6 flex justify-between">
        <Button variant="secondary" onClick={() => (step === 0 || (prev && step === 1) ? nav(-1) : setStep(step - 1))}>Back</Button>
        {step < 2 ? <Button onClick={next}>Continue</Button> : <Button onClick={submit} loading={loading}>{prev ? "Resubmit for screening" : "Submit for AI screening"}</Button>}
      </div>
    </div>
  );
}
