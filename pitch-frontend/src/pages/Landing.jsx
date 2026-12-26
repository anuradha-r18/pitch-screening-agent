import {
  ArrowRight, ArrowUpRight, BarChart3, Bell, Brain, Briefcase, CalendarCheck, Check, CheckCircle2, ChevronDown, Clock, FileSearch,
  FileText, Fingerprint, Lock, Menu, MessagesSquare, Rocket, Search, ShieldCheck, Target, TrendingUp, Upload, Video, X, Zap,
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Logo } from "../components/Layout";
import { Button, CountUp, cx, Reveal, ScoreBar, ScoreRing, Sparkle } from "../components/ui";
import { homeFor, useAuth } from "../context/AuthContext";

/* ================================================================== Doodles */
function Squiggle({ className }) {
  return (
    <svg viewBox="0 0 120 14" className={className} fill="none" aria-hidden="true">
      <path d="M2 9c10-8 18 6 28 0s18-8 28 0 18 6 28 0 18-6 32 0" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" />
    </svg>
  );
}

/* ================================================================== Nav */
const LINKS = [["#how", "How it works"], ["#demo", "Product"], ["#simulator", "Scoring"], ["#audience", "Founders & investors"], ["#faq", "FAQ"]];

function Nav() {
  const { user } = useAuth();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return (
    <header className="fixed inset-x-0 top-0 z-40 px-3 pt-3">
      <div className={cx("mx-auto flex h-14 max-w-6xl items-center justify-between rounded-full px-3 pl-4 transition-all duration-300",
        scrolled || open ? "border border-ink/10 bg-white/90 shadow-lift backdrop-blur-xl" : "border border-transparent")}>
        <Logo />
        <nav className="hidden items-center gap-0.5 text-sm font-medium lg:flex">
          {LINKS.map(([href, label]) => (
            <a key={href} href={href} className="rounded-full px-3 py-1.5 text-zinc-700 transition hover:bg-cream-100 hover:text-ink">{label}</a>
          ))}
        </nav>
        <div className="flex items-center gap-1.5">
          {user ? (
            <Link to={homeFor(user)}><Button size="sm">Open dashboard <ArrowRight className="h-3.5 w-3.5" /></Button></Link>
          ) : (
            <>
              <Link to="/login" className="hidden sm:block"><Button variant="ghost" size="sm">Log in</Button></Link>
              <Link to="/signup"><Button size="sm">Get started</Button></Link>
            </>
          )}
          <button onClick={() => setOpen(!open)} aria-label="Menu" className="rounded-full p-2 text-ink hover:bg-cream-100 lg:hidden">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>
      {open && (
        <div className="mx-auto mt-2 max-w-6xl animate-scale-in rounded-3xl border border-ink/10 bg-white p-3 shadow-lift lg:hidden">
          {LINKS.map(([href, label]) => (
            <a key={href} href={href} onClick={() => setOpen(false)} className="block rounded-2xl px-3 py-2.5 text-[15px] font-medium text-zinc-800 hover:bg-cream-100">{label}</a>
          ))}
          {!user && <Link to="/login" className="mt-2 block"><Button variant="secondary" className="w-full">Log in</Button></Link>}
        </div>
      )}
    </header>
  );
}

/* ================================================================== Live product demo (illustrative) */
const STAGES = [
  { key: "upload", label: "Upload", icon: Upload },
  { key: "interview", label: "Interview", icon: MessagesSquare },
  { key: "verify", label: "Verify", icon: Search },
  { key: "score", label: "Score", icon: BarChart3 },
  { key: "match", label: "Match", icon: Target },
];
const STAGE_MS = 5200;

function UploadPanel() {
  const sections = ["Problem", "Solution", "Target customers", "Market size", "Business model", "Competition", "USP",
    "Traction", "Team", "Financials", "Funding ask", "Use of funds", "Go-to-market"];
  return (
    <div className="grid gap-5 md:grid-cols-[1fr_1.2fr]">
      <div className="rounded-2xl bg-cream-100 p-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-peach p-2 text-ink"><FileText className="h-5 w-5" /></div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-sm font-semibold text-ink">LedgerLoop_Seed_Deck.pdf</div>
            <div className="text-xs text-zinc-500">14 slides · 2.3 MB</div>
          </div>
          <CheckCircle2 className="h-5 w-5 text-emerald-600" />
        </div>
        <div className="mt-4 h-2 overflow-hidden rounded-full bg-white">
          <div className="h-full origin-left animate-progress rounded-full bg-brand-600" style={{ animationDuration: "1.8s" }} />
        </div>
        <div className="mt-4 space-y-2 text-xs text-zinc-600">
          <div className="flex items-center gap-2"><ShieldCheck className="h-3.5 w-3.5 text-emerald-600" /> Spam & gibberish check passed</div>
          <div className="flex items-center gap-2"><Fingerprint className="h-3.5 w-3.5 text-brand-600" /> 2 similar past ideas found</div>
        </div>
      </div>
      <div>
        <div className="mb-2 text-xs font-semibold text-zinc-500">13 pitch elements extracted</div>
        <div className="flex flex-wrap gap-1.5">
          {sections.map((s, i) => (
            <span key={s} className="animate-scale-in rounded-full bg-lime-soft px-2.5 py-1 text-xs font-medium text-ink"
              style={{ animationDelay: `${300 + i * 110}ms` }}>
              <Check className="-mt-0.5 mr-1 inline h-3 w-3" />{s}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

function InterviewPanel() {
  const msgs = [
    ["ai", "You mention 1,200 paying merchants. What share are on annual plans, and what's monthly churn?"],
    ["me", "Most are happy customers and churn is low."],
    ["ai", "Could you give a number? “Low” is hard to assess — e.g. churn over the last 3 months."],
    ["me", "Monthly logo churn has averaged 2.1% since July; 38% are on annual plans."],
  ];
  return (
    <div className="mx-auto max-w-xl space-y-3">
      {msgs.map(([who, text], i) => (
        <div key={i} className={cx("flex animate-slide-up", who === "me" && "justify-end")} style={{ animationDelay: `${i * 900}ms` }}>
          <div className={cx("max-w-[85%] rounded-3xl px-4 py-2.5 text-sm",
            who === "ai" ? "rounded-tl-md bg-cream-100 text-ink" : "rounded-tr-md bg-brand-600 text-white")}>
            {who === "ai" && i === 2 && <div className="mb-1 inline-flex items-center gap-1 rounded-full bg-butter px-2 py-0.5 text-[11px] font-semibold text-ink">Follow-up · vague answer</div>}
            <div>{text}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

function VerifyPanel() {
  const claims = [
    ["Indian SME accounting software market ≈ $1.2B", "Verified", "bg-mint", "2 sources"],
    ["1,200 paying merchants", "Can't verify", "bg-cream-200", "Private data"],
    ["No competitor offers GST auto-filing", "Contradicted", "bg-peach", "3 sources"],
    ["22% month-on-month revenue growth", "Partly supported", "bg-sky", "Interview"],
  ];
  return (
    <div className="space-y-2">
      {claims.map(([c, s, tone, src], i) => (
        <div key={c} className="flex animate-slide-up items-center gap-3 rounded-2xl border border-cream-200 bg-white px-4 py-3" style={{ animationDelay: `${i * 250}ms` }}>
          <Search className="h-4 w-4 shrink-0 text-zinc-400" />
          <span className="min-w-0 flex-1 truncate text-sm font-medium text-ink">{c}</span>
          <span className="hidden text-xs text-zinc-500 sm:inline">{src}</span>
          <span className={cx("whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-semibold text-ink", tone)}>{s}</span>
        </div>
      ))}
    </div>
  );
}

function ScorePanel() {
  const cats = [["Problem & Solution", 8.2], ["Market Opportunity", 7.6], ["Business Model", 7.9], ["Traction", 8.4], ["Founding Team", 8.8]];
  return (
    <div className="grid items-center gap-6 md:grid-cols-[auto_1fr]">
      <div className="mx-auto"><ScoreRing score={8.1} size={150} /></div>
      <div className="space-y-3">
        {cats.map(([l, s], i) => (
          <div key={l} className="animate-slide-up" style={{ animationDelay: `${i * 120}ms` }}>
            <div className="mb-1 flex justify-between text-sm"><span className="text-zinc-700">{l}</span><span className="font-semibold tabular-nums text-ink">{s}</span></div>
            <ScoreBar score={s} />
          </div>
        ))}
        <div className="pt-1 text-xs text-zinc-600"><span className="rounded-full bg-mint px-2 py-0.5 font-semibold text-ink">Qualified</span> above the 7.0 threshold</div>
      </div>
    </div>
  );
}

function MatchPanel() {
  const inv = [["Priya S.", "Northstar Ventures", 92, "Meeting booked", "bg-mint", "bg-butter"], ["Arjun M.", "Seedwell Capital", 81, "Reviewing", "bg-sky", "bg-peach"], ["Lena K.", "Angel", 74, "18h left to reply", "bg-butter", "bg-lilac"]];
  return (
    <div className="grid gap-3 sm:grid-cols-3">
      {inv.map(([n, f, m, s, tone, av], i) => (
        <div key={n} className="animate-slide-up rounded-2xl border border-cream-200 bg-white p-4" style={{ animationDelay: `${i * 200}ms` }}>
          <div className="flex items-center gap-2.5">
            <div className={cx("flex h-9 w-9 items-center justify-center rounded-full text-xs font-bold text-ink", av)}>{n.split(" ").map((x) => x[0]).join("")}</div>
            <div className="min-w-0"><div className="truncate text-sm font-semibold text-ink">{n}</div><div className="truncate text-xs text-zinc-500">{f}</div></div>
          </div>
          <div className="mt-4 flex items-end justify-between">
            <div><div className="font-display text-3xl font-bold text-ink">{m}%</div><div className="text-[11px] text-zinc-500">thesis fit</div></div>
            {i === 0 && <Video className="h-5 w-5 text-brand-600" />}
          </div>
          <span className={cx("mt-3 inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold text-ink", tone)}>{s}</span>
        </div>
      ))}
    </div>
  );
}

const PANELS = { upload: UploadPanel, interview: InterviewPanel, verify: VerifyPanel, score: ScorePanel, match: MatchPanel };

function Sticker({ className, children, rotate = 0 }) {
  return (
    <div className={cx("pointer-events-none absolute z-10 hidden animate-wiggle items-center gap-2 rounded-2xl border border-ink px-3 py-2 text-sm font-semibold text-ink shadow-hard xl:flex", className)}
      style={{ "--r": `${rotate}deg`, transform: `rotate(${rotate}deg)` }}>
      {children}
    </div>
  );
}

function LiveDemo() {
  const [i, setI] = useState(0);
  const [paused, setPaused] = useState(false);
  useEffect(() => {
    if (paused) return;
    const t = setTimeout(() => setI((x) => (x + 1) % STAGES.length), STAGE_MS);
    return () => clearTimeout(t);
  }, [i, paused]);
  const Panel = PANELS[STAGES[i].key];
  return (
    <div id="demo" className="relative mx-auto mt-16 max-w-5xl scroll-mt-28" onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}>
      <Sticker className="-left-10 top-16 bg-lime" rotate={-8}><CheckCircle2 className="h-4 w-4" /> 4 claims verified</Sticker>
      <Sticker className="-right-8 top-40 bg-butter [animation-delay:-2s]" rotate={6}><BarChart3 className="h-4 w-4" /> Score 8.1 / 10</Sticker>
      <Sticker className="-left-6 bottom-20 bg-peach [animation-delay:-3.5s]" rotate={5}><CalendarCheck className="h-4 w-4" /> Meeting booked</Sticker>

      <div className="overflow-hidden rounded-[28px] border border-ink bg-white text-left shadow-hard">
        <div className="flex items-center gap-1.5 border-b border-cream-200 bg-cream-100/60 px-4 py-3">
          <span className="h-3 w-3 rounded-full border border-ink/20 bg-coral" /><span className="h-3 w-3 rounded-full border border-ink/20 bg-butter" /><span className="h-3 w-3 rounded-full border border-ink/20 bg-mint" />
          <div className="mx-auto flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-[11px] text-zinc-500 ring-1 ring-cream-200"><Lock className="h-3 w-3" /> pitchscreen.app/founder/pitches/ledgerloop</div>
        </div>
        <div className="no-scrollbar flex gap-1.5 overflow-x-auto px-4 pt-4">
          {STAGES.map((s, idx) => (
            <button key={s.key} onClick={() => setI(idx)}
              className={cx("relative flex items-center gap-2 overflow-hidden whitespace-nowrap rounded-full px-4 py-2 text-sm font-semibold transition",
                idx === i ? "bg-ink text-white" : "bg-cream-100 text-zinc-600 hover:bg-cream-200 hover:text-ink")}>
              <s.icon className="h-4 w-4" />{s.label}
              {idx === i && !paused && (
                <span key={i} className="absolute inset-x-0 bottom-0 block h-[3px] origin-left animate-progress bg-lime" style={{ animationDuration: `${STAGE_MS}ms` }} />
              )}
            </button>
          ))}
        </div>
        <div key={i} className="min-h-[300px] animate-fade-in p-6 sm:p-8"><Panel /></div>
      </div>
      <p className="mt-5 text-center text-xs text-zinc-500">Illustrative example · hover to pause, click a stage to jump</p>
    </div>
  );
}

/* ================================================================== Sections */
const FACTS = [
  [13, "pitch elements analysed", "bg-lime"],
  [9, "weighted scoring criteria", "bg-butter"],
  [5, "evidence levels per claim", "bg-sky"],
  [24, "hour investor window", "bg-peach"],
];

const STEPS = [
  { icon: FileSearch, title: "Submit your pitch", desc: "Upload a deck (PDF, PPTX), a business plan (DOCX) or write it out. Spam and incomplete pitches are filtered out instantly.", span: "lg:col-span-2", tone: "bg-lime-soft" },
  { icon: MessagesSquare, title: "AI investor interview", desc: "Questions specific to your pitch, with follow-ups when answers are vague or contradict the deck.", tone: "bg-white" },
  { icon: Search, title: "Research & verification", desc: "Market and competitor claims are checked against live web sources — every claim labelled, with links.", tone: "bg-sky-soft" },
  { icon: BarChart3, title: "Transparent score", desc: "A weighted score out of 10 across nine criteria, with the reasoning behind every number.", tone: "bg-white" },
  { icon: Target, title: "Matched to investors", desc: "Qualified pitches reach investors whose sector, stage, check size and thesis fit.", tone: "bg-butter-soft" },
  { icon: CalendarCheck, title: "Meetings, scheduled", desc: "Investors accept, decline or book a video call in one click. Invites go to both sides.", span: "lg:col-span-2", tone: "bg-peach-soft" },
  { icon: Fingerprint, title: "Similar-idea intelligence", desc: "Every pitch is compared with anonymised past ideas, so you're asked how you're different — before an investor asks.", span: "sm:col-span-2 lg:col-span-4", tone: "bg-lilac-soft" },
];

const CRITERIA = [
  ["Problem & Solution", 15], ["Market Opportunity", 15], ["Business Model", 15], ["Traction & Validation", 15],
  ["Product & USP", 10], ["Financial Planning", 10], ["Founding Team", 10], ["Answer Consistency", 5], ["Claim Reliability", 5],
];

function SectionTitle({ eyebrow, children, sub, center }) {
  return (
    <Reveal className={cx("max-w-2xl", center && "mx-auto text-center")}>
      <div className="inline-flex items-center gap-1.5 rounded-full border border-ink bg-white px-3 py-1 text-xs font-semibold text-ink">
        <Sparkle className="h-3 w-3 text-coral" />{eyebrow}
      </div>
      <h2 className="mt-5 text-[34px] font-bold leading-[1.05] text-ink sm:text-[52px]">{children}</h2>
      {sub && <p className="mt-4 text-[17px] leading-relaxed text-zinc-600">{sub}</p>}
    </Reveal>
  );
}

function ScoreSimulator() {
  const [vals, setVals] = useState(() => [7, 6, 7, 5, 8, 6, 8, 7, 6]);
  const total = useMemo(() => CRITERIA.reduce((acc, [, w], i) => acc + (vals[i] * w) / 100, 0), [vals]);
  const weakest = useMemo(() => {
    let best = 0;
    CRITERIA.forEach(([, w], i) => { if ((10 - vals[i]) * w > (10 - vals[best]) * CRITERIA[best][1]) best = i; });
    return best;
  }, [vals]);
  const qualified = total >= 7;
  return (
    <section id="simulator" className="scroll-mt-24 py-24">
      <div className="mx-auto max-w-6xl px-5">
        <SectionTitle center eyebrow="Try the scoring model" sub="These are the real weights the platform uses. Drag the sliders and watch the score move — pitches at 7.0 or above qualify for investor review.">
          No black boxes. <span className="marker">Play with it.</span>
        </SectionTitle>
        <Reveal delay={100} className="mt-14 grid gap-5 lg:grid-cols-[1.4fr_1fr]">
          <div className="rounded-[28px] border border-cream-200 bg-white p-6 sm:p-8">
            <div className="grid gap-x-8 gap-y-6 sm:grid-cols-2">
              {CRITERIA.map(([l, w], i) => (
                <label key={l} className="block">
                  <div className="mb-2.5 flex items-center justify-between text-sm">
                    <span className="font-semibold text-ink">{l} <span className="font-normal text-zinc-400">· {w}%</span></span>
                    <span className="w-9 rounded-full bg-cream-100 py-0.5 text-center text-xs font-bold tabular-nums text-ink">{vals[i]}</span>
                  </div>
                  <input type="range" min="0" max="10" step="1" value={vals[i]} className="range w-full" style={{ "--p": `${vals[i] * 10}%` }}
                    onChange={(e) => setVals((v) => v.map((x, j) => (j === i ? Number(e.target.value) : x)))} />
                </label>
              ))}
            </div>
          </div>
          <div className={cx("relative flex flex-col items-center justify-center overflow-hidden rounded-[28px] border border-ink p-8 text-center shadow-hard transition-colors duration-500",
            qualified ? "bg-mint-soft" : "bg-peach-soft")}>
            <Sparkle className={cx("absolute right-6 top-6 h-6 w-6 animate-spin-slow", qualified ? "text-emerald-500" : "text-coral")} />
            <div className="rounded-full bg-white p-3 ring-1 ring-ink/10"><ScoreRing score={Math.round(total * 10) / 10} size={168} /></div>
            <div className={cx("mt-6 inline-flex items-center gap-1.5 rounded-full border border-ink px-3.5 py-1.5 text-sm font-bold text-ink transition-colors",
              qualified ? "bg-mint" : "bg-butter")}>
              {qualified ? <><CheckCircle2 className="h-4 w-4" /> Qualified · sent to investors</> : <><TrendingUp className="h-4 w-4" /> Needs improvement</>}
            </div>
            <p className="mt-4 max-w-xs text-sm text-zinc-700">
              Biggest opportunity: <span className="font-semibold text-ink">{CRITERIA[weakest][0]}</span> — raising it to 10 adds
              <span className="font-bold text-ink"> +{(((10 - vals[weakest]) * CRITERIA[weakest][1]) / 100).toFixed(1)}</span>.
            </p>
            <button onClick={() => setVals(CRITERIA.map(() => 8))} className="mt-5 text-sm font-semibold text-brand-700 underline decoration-2 underline-offset-4 hover:text-ink">Try an investment-ready pitch →</button>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

const AUDIENCE = {
  founder: {
    title: "Know exactly where you stand.",
    cta: ["Submit your pitch", "/signup"],
    items: [
      [Brain, "Investor-grade feedback", "Strengths, gaps and the exact risks investors will raise.", "bg-lime"],
      [TrendingUp, "Actionable improvements", "Concrete recommendations, then resubmit. Every version is tracked.", "bg-butter"],
      [Target, "Reach the right investors", "Matched by sector, stage, check size and thesis — never blasted.", "bg-sky"],
      [Clock, "No ghosting", "Investors get 24 hours. If they don't respond you're told — clearly.", "bg-peach"],
    ],
  },
  investor: {
    title: "Only see what's worth your time.",
    cta: ["Join as an investor", "/signup?role=investor"],
    items: [
      [ShieldCheck, "Pre-screened deal flow", "Spam, incomplete and unrealistic pitches never reach you.", "bg-mint"],
      [Search, "Claims checked with sources", "Every market and traction claim is labelled and linked to evidence.", "bg-sky"],
      [Fingerprint, "Similar-idea intelligence", "See how a pitch compares with anonymised ideas we've evaluated.", "bg-lilac"],
      [Bell, "You stay in control", "AI recommends; you decide. Accept, decline or book in one click.", "bg-butter"],
    ],
  },
};

function Audience() {
  const [who, setWho] = useState("founder");
  const a = AUDIENCE[who];
  return (
    <section id="audience" className="scroll-mt-24 border-y border-cream-200 bg-white py-24">
      <div className="mx-auto max-w-6xl px-5">
        <Reveal className="flex flex-col items-center text-center">
          <div className="relative inline-grid grid-cols-2 rounded-full border border-ink bg-cream p-1 text-sm font-semibold">
            <span className={cx("absolute inset-y-1 left-1 w-[calc(50%-4px)] rounded-full bg-ink transition-transform duration-300", who === "investor" && "translate-x-full")} />
            {[["founder", "For founders", Rocket], ["investor", "For investors", Briefcase]].map(([k, l, I]) => (
              <button key={k} onClick={() => setWho(k)} className={cx("relative z-10 flex items-center justify-center gap-2 rounded-full px-5 py-2 transition-colors", who === k ? "text-white" : "text-zinc-600 hover:text-ink")}>
                <I className="h-4 w-4" />{l}
              </button>
            ))}
          </div>
          <h2 key={who} className="mt-8 animate-fade-in text-[34px] font-bold leading-tight text-ink sm:text-[52px]">{a.title}</h2>
        </Reveal>
        <div key={who + "g"} className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {a.items.map(([I, t, d, tone], idx) => (
            <div key={t} className="card-hover animate-slide-up rounded-[24px] border border-cream-200 bg-cream p-6" style={{ animationDelay: `${idx * 70}ms` }}>
              <div className={cx("inline-flex rounded-2xl border border-ink p-2.5 text-ink", tone)}><I className="h-5 w-5" /></div>
              <h3 className="mt-6 text-lg font-bold text-ink">{t}</h3>
              <p className="mt-2 text-sm leading-relaxed text-zinc-600">{d}</p>
            </div>
          ))}
        </div>
        <div className="mt-10 text-center"><Link to={a.cta[1]}><Button size="xl">{a.cta[0]} <ArrowRight className="h-4 w-4" /></Button></Link></div>
      </div>
    </section>
  );
}

const FAQS = [
  ["Is my pitch kept confidential?", "Yes. Your deck is only visible to you and to the investors it's matched with after it qualifies. Similar-idea comparison uses short anonymised summaries — never your name, company or numbers — and only pitches whose founders opted in are used to calibrate future evaluations."],
  ["Does the AI decide who gets funded?", "No. The AI screens, verifies and scores to save everyone time. Every investment decision — accept, decline or meet — is made by a human investor."],
  ["What happens if my score is below 7?", "You get a full report: category scores with reasoning, unsupported claims, missing information and specific recommendations. You can improve your pitch and resubmit as many times as you like; every version is tracked."],
  ["How are claims fact-checked?", "Key market, competitor and traction claims are searched on the live web. Each is labelled verified, partially supported, unsupported, contradicted or cannot be verified — with the sources. Private data that can't be checked is never treated as negative evidence."],
  ["What if an investor doesn't respond?", "Investors have a 24-hour window. If they don't respond, the status becomes “No response” — which is clearly different from a rejection — and you're notified by email."],
  ["Which file formats are supported?", "PDF, PowerPoint (PPTX), Word (DOCX) and plain text, up to 15 MB — or you can type your pitch directly."],
];

function Faq() {
  const [open, setOpen] = useState(0);
  return (
    <section id="faq" className="scroll-mt-24 py-24">
      <div className="mx-auto grid max-w-6xl gap-12 px-5 lg:grid-cols-[1fr_1.6fr]">
        <div>
          <SectionTitle eyebrow="FAQ" sub="Anything else? Create an account and look around — it's free for founders.">Questions, <span className="marker marker-butter">answered.</span></SectionTitle>
        </div>
        <Reveal delay={100} className="space-y-3">
          {FAQS.map(([q, a], i) => (
            <div key={q} className={cx("overflow-hidden rounded-[22px] border bg-white transition-all", open === i ? "border-ink shadow-hard" : "border-cream-200")}>
              <button onClick={() => setOpen(open === i ? -1 : i)} aria-expanded={open === i}
                className="flex w-full items-center justify-between gap-4 px-6 py-5 text-left text-[16px] font-semibold text-ink">
                {q}
                <span className={cx("flex h-8 w-8 shrink-0 items-center justify-center rounded-full transition-all duration-300", open === i ? "rotate-180 bg-lime" : "bg-cream-100")}>
                  <ChevronDown className="h-4 w-4" />
                </span>
              </button>
              <div className={cx("grid transition-all duration-300 ease-out", open === i ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0")}>
                <div className="overflow-hidden"><p className="px-6 pb-5 text-[15px] leading-relaxed text-zinc-600">{a}</p></div>
              </div>
            </div>
          ))}
        </Reveal>
      </div>
    </section>
  );
}

const MARQUEE = [["Fintech", "bg-lime"], ["SaaS", "bg-white"], ["Climate", "bg-mint"], ["Healthtech", "bg-white"], ["Edtech", "bg-butter"], ["AI / ML", "bg-white"],
  ["Agritech", "bg-sky"], ["D2C", "bg-white"], ["Logistics", "bg-peach"], ["Deep tech", "bg-white"], ["Marketplaces", "bg-lilac"], ["Mobility", "bg-white"]];

/* ================================================================== Page */
export default function Landing() {
  return (
    <div className="bg-cream">
      <Nav />

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="bg-grid pointer-events-none absolute inset-0 [mask-image:radial-gradient(ellipse_at_top,black_25%,transparent_70%)]" />
        <div className="pointer-events-none absolute -right-24 top-24 h-72 w-72 rounded-full bg-butter/60 blur-3xl" />
        <div className="pointer-events-none absolute -left-24 top-72 h-72 w-72 rounded-full bg-sky/50 blur-3xl" />
        <div className="relative mx-auto max-w-6xl px-5 pb-20 pt-32 text-center sm:pt-40">
          <a href="#demo" className="group inline-flex animate-slide-up items-center gap-2 rounded-full border border-ink bg-white py-1 pl-1 pr-3 text-xs font-medium text-ink shadow-hard-sm transition hover:-translate-y-0.5">
            <span className="rounded-full bg-lime px-2 py-0.5 font-bold">New</span>
            Similar-idea detection & differentiation interviews
            <ArrowRight className="h-3 w-3 transition group-hover:translate-x-0.5" />
          </a>
          <h1 className="relative mx-auto mt-8 max-w-4xl animate-slide-up text-[46px] font-extrabold leading-[1] text-ink [animation-delay:80ms] sm:text-[84px]">
            Every pitch, screened like a <span className="marker">partner</span> would.
            <Sparkle className="absolute -right-2 -top-6 hidden h-10 w-10 animate-spin-slow text-coral sm:block" />
          </h1>
          <Squiggle className="mx-auto mt-4 h-4 w-32 animate-slide-up text-brand-600 [animation-delay:120ms]" />
          <p className="mx-auto mt-6 max-w-2xl animate-slide-up text-lg leading-relaxed text-zinc-600 [animation-delay:160ms]">
            PitchScreen interviews founders, fact-checks their claims against the web and scores every pitch — so investors only meet startups that are genuinely ready, and founders get feedback that actually helps.
          </p>
          <div className="mt-10 flex animate-slide-up flex-col items-center justify-center gap-3 [animation-delay:240ms] sm:flex-row">
            <Link to="/signup"><Button size="xl" className="w-60">Submit your pitch <ArrowRight className="h-4 w-4" /></Button></Link>
            <Link to="/signup?role=investor"><Button size="xl" variant="white" className="w-60">Join as an investor</Button></Link>
          </div>
          <div className="mt-7 flex animate-slide-up flex-wrap items-center justify-center gap-x-6 gap-y-2 text-sm font-medium text-zinc-600 [animation-delay:320ms]">
            <span className="flex items-center gap-1.5"><CheckCircle2 className="h-4 w-4 text-emerald-600" /> Free for founders</span>
            <span className="flex items-center gap-1.5"><Lock className="h-4 w-4 text-emerald-600" /> Confidential by default</span>
            <span className="flex items-center gap-1.5"><Zap className="h-4 w-4 text-emerald-600" /> Results in minutes</span>
          </div>
          <LiveDemo />
        </div>

        {/* Sector marquee */}
        <div className="relative border-y border-ink bg-ink py-4">
          <div className="overflow-hidden">
            <div className="flex w-max animate-marquee items-center gap-3 hover:[animation-play-state:paused]">
              {[...MARQUEE, ...MARQUEE].map(([m, tone], i) => (
                <span key={i} className="flex items-center gap-3">
                  <span className={cx("whitespace-nowrap rounded-full px-4 py-1.5 text-sm font-semibold text-ink", tone)}>{m}</span>
                  <Sparkle className="h-3.5 w-3.5 text-lime" />
                </span>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Facts */}
      <section className="mx-auto max-w-6xl px-5 pt-20">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {FACTS.map(([n, l, tone], i) => (
            <Reveal key={l} delay={i * 80} className={cx("rounded-[24px] p-6 transition hover:-rotate-1", tone)}>
              <div className="font-display text-6xl font-extrabold text-ink"><CountUp value={n} /></div>
              <div className="mt-2 text-sm font-semibold text-ink/80">{l}</div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* How it works — bento */}
      <section id="how" className="scroll-mt-24 py-24">
        <div className="mx-auto max-w-6xl px-5">
          <SectionTitle eyebrow="How it works" sub="An AI agent runs the first screening round end-to-end. Humans make every investment decision.">
            From deck to meeting, <span className="marker marker-peach">minus the noise.</span>
          </SectionTitle>
          <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((s, i) => (
              <Reveal key={s.title} delay={(i % 4) * 70} className={s.span}>
                <div className={cx("card-hover group relative h-full overflow-hidden rounded-[24px] border border-cream-200 p-7", s.tone)}>
                  <div className="absolute right-6 top-5 font-display text-6xl font-extrabold text-ink/[.07] transition-colors group-hover:text-ink/15">{String(i + 1).padStart(2, "0")}</div>
                  <div className="relative inline-flex rounded-full border border-ink bg-white p-3 text-ink transition-transform duration-300 group-hover:-rotate-12"><s.icon className="h-5 w-5" /></div>
                  <h3 className="relative mt-6 text-xl font-bold text-ink">{s.title}</h3>
                  <p className="relative mt-2 max-w-md text-[15px] leading-relaxed text-zinc-600">{s.desc}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      <ScoreSimulator />
      <Audience />
      <Faq />

      {/* CTA */}
      <section className="px-5 pb-24">
        <Reveal className="relative mx-auto max-w-6xl overflow-hidden rounded-[36px] border border-ink bg-brand-600 px-6 py-20 text-center text-white shadow-hard sm:px-16">
          <Sparkle className="absolute left-10 top-10 h-10 w-10 animate-spin-slow text-lime" />
          <Sparkle className="absolute bottom-12 right-14 h-7 w-7 animate-spin-slow text-butter [animation-direction:reverse]" />
          <div className="absolute -bottom-16 -left-16 h-56 w-56 rounded-full border-[28px] border-white/10" />
          <div className="absolute -right-10 -top-20 h-60 w-60 rounded-full bg-white/10" />
          <div className="relative">
            <h2 className="mx-auto max-w-3xl text-[36px] font-extrabold leading-[1.02] sm:text-[60px]">Ready to see how your pitch <span className="relative inline-block -rotate-2 rounded-xl bg-lime px-3 text-ink">scores?</span></h2>
            <p className="mx-auto mt-6 max-w-lg text-lg text-brand-100">It takes about 10 minutes. Your pitch stays confidential, and the feedback is yours to keep.</p>
            <div className="mt-10 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link to="/signup"><Button size="xl" variant="lime">Submit your pitch <ArrowUpRight className="h-4 w-4" /></Button></Link>
              <Link to="/login"><Button size="xl" variant="white">I already have an account</Button></Link>
            </div>
          </div>
        </Reveal>
      </section>

      <footer className="border-t border-cream-200 bg-white">
        <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 sm:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-zinc-600">AI-powered pitch screening for early-stage investing. Recommendations support — never replace — human investment decisions.</p>
          </div>
          {[
            ["Product", [["How it works", "#how"], ["Live demo", "#demo"], ["Scoring model", "#simulator"], ["FAQ", "#faq"]]],
            ["Founders", [["Submit a pitch", "/signup"], ["Log in", "/login"], ["Resubmit & improve", "#faq"]]],
            ["Investors", [["Join as investor", "/signup?role=investor"], ["Deal flow", "/login"], ["Thesis matching", "#audience"]]],
          ].map(([h, links]) => (
            <div key={h}>
              <div className="text-sm font-bold text-ink">{h}</div>
              <ul className="mt-4 space-y-2.5 text-sm">
                {links.map(([l, href]) => (
                  <li key={l}>{href.startsWith("#") ? <a href={href} className="text-zinc-600 transition hover:text-ink hover:underline">{l}</a> : <Link to={href} className="text-zinc-600 transition hover:text-ink hover:underline">{l}</Link>}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="border-t border-cream-200">
          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-5 py-6 text-xs text-zinc-500 sm:flex-row">
            <p>© {new Date().getFullYear()} PitchScreen. All rights reserved.</p>
            <p className="flex items-center gap-1.5"><Lock className="h-3 w-3" /> Pitches are confidential. AI models are never retrained on your data.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
