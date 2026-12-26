import { ArrowLeft, BarChart3, Briefcase, CalendarCheck, Eye, EyeOff, MessagesSquare, Rocket, SearchCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { errorMessage } from "../api/client";
import { Logo } from "../components/Layout";
import { Alert, Button, cx, Field, Sparkle, useToast } from "../components/ui";
import { homeFor, useAuth } from "../context/AuthContext";

const HIGHLIGHTS = [
  { icon: MessagesSquare, title: "AI investor interview", text: "Contextual questions and follow-ups when answers are vague." },
  { icon: SearchCheck, title: "Claims verified with sources", text: "Every key claim labelled and linked to live web evidence." },
  { icon: BarChart3, title: "Transparent 10-point score", text: "Nine weighted criteria, each with written reasoning." },
  { icon: CalendarCheck, title: "Straight to a meeting", text: "Qualified pitches reach matched investors within 24 hours." },
];

function Shell({ title, subtitle, children, footer }) {
  const [i, setI] = useState(0);
  useEffect(() => {
    const t = setInterval(() => setI((x) => (x + 1) % HIGHLIGHTS.length), 3500);
    return () => clearInterval(t);
  }, []);
  return (
    <div className="flex min-h-screen bg-cream">
      <div className="relative flex flex-1 flex-col px-6 py-8">
        <div className="mx-auto flex w-full max-w-sm items-center justify-between">
          <Logo />
          <Link to="/" className="flex items-center gap-1 text-sm text-zinc-500 transition hover:text-zinc-900"><ArrowLeft className="h-4 w-4" /> Home</Link>
        </div>
        <div className="flex flex-1 flex-col justify-center">
          <div className="mx-auto w-full max-w-sm animate-slide-up py-10">
            <h1 className="text-[40px] font-extrabold leading-tight text-ink">{title}</h1>
            <p className="mt-2 text-sm text-zinc-500">{subtitle}</p>
            <div className="mt-8">{children}</div>
            <p className="mt-8 text-center text-sm text-zinc-500">{footer}</p>
          </div>
        </div>
      </div>
      <div className="relative hidden flex-1 p-3 lg:block">
        <div className="relative flex h-full flex-col justify-between overflow-hidden rounded-[32px] border border-ink bg-sky-soft p-12 text-ink">
          <div className="bg-grid pointer-events-none absolute inset-0 opacity-70" />
          <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-butter" />
          <div className="pointer-events-none absolute -bottom-20 -left-10 h-56 w-56 rounded-full border-[26px] border-lime" />
          <Sparkle className="pointer-events-none absolute right-16 top-44 h-9 w-9 animate-spin-slow text-coral" />
          <div className="relative inline-flex w-fit items-center gap-2 rounded-full border border-ink bg-white px-3 py-1 text-xs font-semibold">
            <span className="relative flex h-2 w-2"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-500 opacity-75" /><span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" /></span>
            AI screening is live
          </div>
          <div className="relative">
            <h2 className="max-w-md text-[44px] font-extrabold leading-[1.02]">
              A fair, rigorous first look for <span className="marker">every founder.</span>
            </h2>
            <div className="mt-10 space-y-3">
              {HIGHLIGHTS.map((h, idx) => (
                <button key={h.title} type="button" onClick={() => setI(idx)}
                  className={cx("flex w-full max-w-md items-start gap-4 rounded-[20px] border p-4 text-left transition-all duration-500",
                    idx === i ? "translate-x-2 border-ink bg-white shadow-hard" : "border-transparent opacity-60 hover:opacity-100")}>
                  <div className={cx("rounded-full border p-2.5 transition", idx === i ? "border-ink bg-lime" : "border-ink/20 bg-white/60")}><h.icon className="h-5 w-5" /></div>
                  <div><div className="font-bold">{h.title}</div><div className="mt-0.5 text-sm text-zinc-600">{h.text}</div></div>
                </button>
              ))}
            </div>
          </div>
          <p className="relative text-xs font-medium text-zinc-600">AI recommendations support — never replace — human investment decisions.</p>
        </div>
      </div>
    </div>
  );
}

function PasswordInput({ value, onChange, autoComplete, showStrength }) {
  const [show, setShow] = useState(false);
  const score = [value.length >= 8, /[A-Z]/.test(value) && /[a-z]/.test(value), /\d/.test(value), /[^A-Za-z0-9]/.test(value)].filter(Boolean).length;
  const labels = ["Too short", "Weak", "Fair", "Good", "Strong"];
  const colors = ["bg-red-500", "bg-red-500", "bg-amber-500", "bg-emerald-500", "bg-emerald-600"];
  const level = value.length < 8 ? 0 : score;
  return (
    <>
      <div className="relative">
        <input className="input pr-10" type={show ? "text" : "password"} required value={value} onChange={onChange} autoComplete={autoComplete} />
        <button type="button" onClick={(e) => { e.preventDefault(); setShow(!show); }} aria-label={show ? "Hide password" : "Show password"}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-1 text-zinc-400 transition hover:bg-cream-100 hover:text-zinc-700">
          {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {showStrength && value && (
        <div className="mt-2 flex items-center gap-2">
          <div className="flex flex-1 gap-1">{[1, 2, 3, 4].map((n) => <div key={n} className={cx("h-1 flex-1 rounded-full transition-colors duration-300", n <= Math.max(1, level) ? colors[level] : "bg-zinc-200")} />)}</div>
          <span className="w-16 text-right text-xs text-zinc-500">{labels[level]}</span>
        </div>
      )}
    </>
  );
}

export function Login() {
  const { login, user } = useAuth();
  const { toast } = useToast();
  const [params] = useSearchParams();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to={homeFor(user)} replace />;

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const u = await login(email.trim(), password);
      toast(`Signed in as ${u.full_name}`, { title: "Welcome back" });
      nav(params.get("next") || homeFor(u), { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Shell title="Welcome back" subtitle="Log in to your founder or investor account." footer={<>No account? <Link to="/signup" className="font-semibold text-brand-700 underline decoration-2 underline-offset-2 hover:text-ink">Sign up</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        {error && <Alert type="error">{error}</Alert>}
        <Field label="Email"><input className="input" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
        <Field label="Password"><PasswordInput value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" /></Field>
        <Button type="submit" loading={loading} className="w-full" size="lg">Log in</Button>
      </form>
    </Shell>
  );
}

export function Signup() {
  const { signup, user } = useAuth();
  const { toast } = useToast();
  const [params] = useSearchParams();
  const nav = useNavigate();
  const [role, setRole] = useState(params.get("role") === "investor" ? "investor" : "founder");
  const [form, setForm] = useState({ full_name: "", email: "", password: "", phone: "", firm_name: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to={homeFor(user)} replace />;
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    if (form.password.length < 8) return setError("Password must be at least 8 characters.");
    setLoading(true);
    try {
      const body = { ...form, role, email: form.email.trim() };
      if (!body.phone) delete body.phone;
      if (role !== "investor" || !body.firm_name) delete body.firm_name;
      const u = await signup(body);
      toast(u.role === "investor" ? "Set up your investment profile to start receiving matched pitches." : "Let's submit your first pitch.", { title: "Account created" });
      nav(u.role === "investor" ? "/investor/profile?welcome=1" : "/founder/new", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Shell title="Create your account" subtitle="Start screening pitches in minutes." footer={<>Already have an account? <Link to="/login" className="font-semibold text-brand-700 underline decoration-2 underline-offset-2 hover:text-ink">Log in</Link></>}>
      <div className="mb-6 grid grid-cols-2 gap-3" role="radiogroup" aria-label="Account type">
        {[["founder", "I'm a founder", "Get my pitch screened", Rocket], ["investor", "I'm an investor", "Receive matched deals", Briefcase]].map(([r, label, sub, Icon]) => (
          <button key={r} type="button" role="radio" aria-checked={role === r} onClick={() => setRole(r)}
            className={cx("relative rounded-2xl border p-3.5 text-left transition-all",
              role === r ? "border-ink bg-lime-soft shadow-hard-sm" : "border-cream-300 bg-white hover:border-ink")}>
            <span className={cx("absolute right-3 top-3 h-4 w-4 rounded-full border-2 transition", role === r ? "border-ink bg-ink shadow-[inset_0_0_0_2px_#EEFBC4]" : "border-zinc-300")} />
            <Icon className={cx("h-5 w-5", role === r ? "text-ink" : "text-zinc-400")} />
            <div className="mt-2 text-sm font-semibold text-zinc-900">{label}</div>
            <div className="text-xs text-zinc-500">{sub}</div>
          </button>
        ))}
      </div>
      <form onSubmit={submit} className="space-y-4">
        {error && <Alert type="error">{error}</Alert>}
        <Field label="Full name"><input className="input" required value={form.full_name} onChange={set("full_name")} autoComplete="name" /></Field>
        <Field label="Work email"><input className="input" type="email" required value={form.email} onChange={set("email")} autoComplete="email" /></Field>
        {role === "founder" ? (
          <Field label="Phone number" optional><input className="input" type="tel" value={form.phone} onChange={set("phone")} placeholder="+91 98765 43210" autoComplete="tel" /></Field>
        ) : (
          <Field label="Firm / fund" optional><input className="input" value={form.firm_name} onChange={set("firm_name")} placeholder="e.g. Northstar Ventures or Angel" /></Field>
        )}
        <Field label="Password" hint="At least 8 characters."><PasswordInput value={form.password} onChange={set("password")} autoComplete="new-password" showStrength /></Field>
        <Button type="submit" loading={loading} className="w-full" size="lg">Create {role} account</Button>
        <p className="text-center text-xs text-zinc-400">By signing up you agree that submitted pitches are processed by AI for screening.</p>
      </form>
    </Shell>
  );
}
