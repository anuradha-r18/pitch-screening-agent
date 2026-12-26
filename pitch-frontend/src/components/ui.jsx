import { AlertCircle, CheckCircle2, Info, Loader2, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";

export const cx = (...c) => c.filter(Boolean).join(" ");

/* ------------------------------------------------------------------ Button */
const variants = {
  primary: "bg-brand-600 text-white hover:bg-brand-700 shadow-sm",
  secondary: "bg-white text-ink border border-ink/15 hover:border-ink hover:bg-white shadow-sm",
  ghost: "text-zinc-600 hover:text-ink hover:bg-cream-100",
  danger: "bg-white text-red-600 border border-red-200 hover:bg-red-50",
  dark: "bg-ink text-white hover:bg-zinc-800",
  lime: "bg-lime text-ink border border-ink shadow-hard-sm hover:-translate-y-0.5 hover:shadow-hard",
  white: "bg-white text-ink border border-ink shadow-hard-sm hover:-translate-y-0.5 hover:shadow-hard",
};
const sizes = { sm: "h-8 px-3 text-[13px]", md: "h-9 px-4 text-sm", lg: "h-11 px-5 text-[15px]", xl: "h-12 px-6 text-[15px]" };

export function Button({ variant = "primary", size = "md", loading, disabled, className, children, icon: Icon, ...props }) {
  return (
    <button
      disabled={disabled || loading}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition active:scale-[.98] disabled:cursor-not-allowed disabled:opacity-60",
        variants[variant], sizes[size], className
      )}
      {...props}
    >
      {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : Icon ? <Icon className="h-4 w-4" /> : null}
      {children}
    </button>
  );
}

/* ------------------------------------------------------------------ Layout bits */
export function Card({ className, children, ...props }) {
  return <div className={cx("card", className)} {...props}>{children}</div>;
}

export function CardHeader({ title, subtitle, action, icon: Icon }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-cream-200 px-5 py-4">
      <div className="flex items-start gap-3">
        {Icon && <div className="mt-0.5 rounded-lg bg-butter-soft p-1.5 text-ink"><Icon className="h-4 w-4" /></div>}
        <div>
          <h3 className="text-[16px] font-semibold text-ink">{title}</h3>
          {subtitle && <p className="mt-0.5 text-[13px] text-zinc-500">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions, eyebrow }) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && <div className="eyebrow mb-1">{eyebrow}</div>}
        <h1 className="text-[28px] font-bold leading-tight text-ink sm:text-[34px]">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-zinc-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Field({ label, hint, error, children, optional }) {
  // Wrapping the control in <label> associates the text with the input (click-to-focus, screen readers).
  return (
    <div>
      <label className="block">
        {label && (
          <span className="label">
            {label} {optional && <span className="font-normal text-zinc-400">(optional)</span>}
          </span>
        )}
        {children}
      </label>
      {hint && !error && <p className="mt-1 text-xs text-zinc-500">{hint}</p>}
      {error && <p className="mt-1 text-xs text-red-600">{error}</p>}
    </div>
  );
}

export function Spinner({ className }) {
  return <Loader2 className={cx("h-5 w-5 animate-spin text-brand-600", className)} />;
}

export function Skeleton({ className }) {
  return <div className={cx("relative overflow-hidden rounded-md bg-cream-200 before:absolute before:inset-0 before:-translate-x-full before:animate-shimmer before:bg-gradient-to-r before:from-transparent before:via-white/60 before:to-transparent", className)} />;
}

export function PageLoader({ label = "Loading…" }) {
  // Skeleton of a typical page (header, stat row, list) so the layout doesn't jump when data arrives.
  return (
    <div className="animate-fade-in" aria-busy="true" aria-label={label}>
      <Skeleton className="h-3 w-24" />
      <Skeleton className="mt-3 h-7 w-64" />
      <Skeleton className="mt-2 h-4 w-80 max-w-full" />
      <div className="mt-8 grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((i) => <Skeleton key={i} className="h-24 rounded-2xl" />)}
      </div>
      <div className="mt-6 space-y-3">
        {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-16 rounded-xl" />)}
      </div>
    </div>
  );
}

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <div className="relative flex flex-col items-center justify-center overflow-hidden rounded-[20px] border-2 border-dashed border-cream-300 bg-white px-6 py-16 text-center">
      <div className="bg-dots pointer-events-none absolute inset-0 opacity-50 [mask-image:radial-gradient(ellipse_at_center,black,transparent_70%)]" />
      {Icon && (
        <div className="relative mb-4">
                    <div className="relative -rotate-6 rounded-2xl border border-ink bg-lime p-3.5 text-ink shadow-hard-sm"><Icon className="h-6 w-6" /></div>
        </div>
      )}
      <h3 className="relative text-lg font-semibold text-ink">{title}</h3>
      {description && <p className="relative mt-1 max-w-sm text-sm text-zinc-500">{description}</p>}
      {action && <div className="relative mt-6">{action}</div>}
    </div>
  );
}

const alertStyles = {
  error: ["border-red-200 bg-red-50 text-red-800", AlertCircle],
  success: ["border-emerald-200 bg-emerald-50 text-emerald-800", CheckCircle2],
  info: ["border-sky bg-sky-soft text-brand-900", Info],
  warning: ["border-amber-200 bg-amber-50 text-amber-900", AlertCircle],
};
export function Alert({ type = "info", title, children, className }) {
  const [style, Icon] = alertStyles[type];
  return (
    <div className={cx("flex gap-3 rounded-xl border px-4 py-3 text-sm", style, className)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" />
      <div>
        {title && <div className="font-medium">{title}</div>}
        {children && <div className={title ? "mt-0.5 opacity-90" : ""}>{children}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Badges */
export function Badge({ tone = "zinc", children, className, dot }) {
  const tones = {
    zinc: "bg-cream-100 text-zinc-700 ring-cream-300",
    brand: "bg-brand-50 text-brand-800 ring-brand-200",
    green: "bg-mint-soft text-emerald-800 ring-mint",
    amber: "bg-butter-soft text-amber-900 ring-butter",
    red: "bg-peach-soft text-red-800 ring-peach",
    blue: "bg-sky-soft text-sky-900 ring-sky",
    violet: "bg-lilac-soft text-violet-900 ring-lilac",
  };
  return (
    <span className={cx("inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset", tones[tone], className)}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

export const PITCH_STATUS = {
  submitted: ["Queued", "zinc"],
  validating: ["Validating", "blue"],
  analyzing: ["Analyzing", "blue"],
  interview: ["Interview pending", "violet"],
  evaluating: ["Evaluating", "blue"],
  qualified: ["Qualified", "green"],
  needs_improvement: ["Needs improvement", "amber"],
  invalid: ["Not a valid pitch", "red"],
  failed: ["Processing error", "red"],
  superseded: ["Superseded", "zinc"],
};
export const MATCH_STATUS = {
  forwarded: ["Awaiting response", "blue"],
  viewed: ["Viewed", "violet"],
  accepted: ["Interested", "green"],
  declined: ["Declined", "red"],
  meeting_scheduled: ["Meeting scheduled", "green"],
  no_response: ["No response", "amber"],
};
export const EVIDENCE = {
  verified: ["Verified", "green"],
  partially_supported: ["Partially supported", "blue"],
  unsupported: ["Unsupported", "amber"],
  contradicted: ["Contradicted", "red"],
  unverifiable: ["Cannot be verified", "zinc"],
};

export function StatusBadge({ status, map = PITCH_STATUS }) {
  const [label, tone] = map[status] || [status, "zinc"];
  return <Badge tone={tone} dot>{label}</Badge>;
}

/* ------------------------------------------------------------------ Scores */
export function scoreTone(score, threshold = 7) {
  if (score == null) return "text-zinc-400";
  if (score >= threshold) return "text-emerald-600";
  if (score >= threshold - 2) return "text-amber-600";
  return "text-red-600";
}

export function ScoreRing({ score, threshold = 7, size = 120, label = "/ 10" }) {
  const r = (size - 12) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(1, (score || 0) / 10));
  const color = score >= threshold ? "#16A34A" : score >= threshold - 2 ? "#F59E0B" : "#FF6A4D";
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke="#F1EBDF" strokeWidth="10" fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth="10" fill="none" strokeLinecap="round"
          strokeDasharray={c} strokeDashoffset={c * (1 - pct)} style={{ transition: "stroke-dashoffset .8s ease" }} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-display text-3xl font-bold text-ink">{score != null ? score.toFixed(1) : "—"}</span>
        <span className="text-xs text-zinc-500">{label}</span>
      </div>
    </div>
  );
}

export function ScoreBar({ score, threshold = 7 }) {
  const color = score >= threshold ? "bg-emerald-500" : score >= threshold - 2 ? "bg-amber-400" : "bg-coral";
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-cream-100">
      <div className={cx("h-full rounded-full transition-all duration-700", color)} style={{ width: `${(score / 10) * 100}%` }} />
    </div>
  );
}

/* ------------------------------------------------------------------ Modal */
export function Modal({ open, onClose, title, children, footer, width = "max-w-lg" }) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div className="absolute inset-0 animate-fade-in bg-ink/40 backdrop-blur-sm" onClick={onClose} />
      <div role="dialog" aria-modal="true" className={cx("relative w-full animate-scale-in rounded-[22px] border border-ink bg-white shadow-hard", width)}>
        <div className="flex items-center justify-between border-b border-cream-200 px-5 py-4">
          <h3 className="text-[15px] font-semibold">{title}</h3>
          <button onClick={onClose} className="rounded-md p-1 text-zinc-400 hover:bg-cream-100 hover:text-zinc-700"><X className="h-4 w-4" /></button>
        </div>
        <div className="px-5 py-5">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-cream-200 bg-cream/60 px-5 py-3 rounded-b-2xl">{footer}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Tabs */
export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="no-scrollbar flex gap-1.5 overflow-x-auto rounded-full border border-cream-200 bg-white p-1 sm:inline-flex">
      {tabs.map((t) => (
        <button key={t.value} onClick={() => onChange(t.value)}
          className={cx("whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors",
            value === t.value ? "bg-ink text-white" : "text-zinc-600 hover:bg-cream-100 hover:text-ink")}>
          {t.label}
          {t.count != null && <span className={cx("ml-1.5 rounded-full px-1.5 py-0.5 text-[11px] tabular-nums transition-colors", value === t.value ? "bg-lime text-ink" : "bg-cream-100 text-zinc-600")}>{t.count}</span>}
        </button>
      ))}
    </div>
  );
}

export function BulletList({ items, icon: Icon, tone = "text-zinc-400", empty = "None identified." }) {
  if (!items?.length) return <p className="text-sm text-zinc-400">{empty}</p>;
  return (
    <ul className="space-y-2">
      {items.map((it, i) => (
        <li key={i} className="flex gap-2.5 text-sm leading-relaxed text-zinc-700">
          {Icon ? <Icon className={cx("mt-0.5 h-4 w-4 shrink-0", tone)} /> : <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-zinc-400" />}
          <span>{it}</span>
        </li>
      ))}
    </ul>
  );
}

export const fmtDate = (iso, opts = {}) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: opts.time === false ? undefined : "short" }) : "—";

export function timeLeft(iso) {
  const ms = new Date(iso) - new Date();
  if (ms <= 0) return "expired";
  const h = Math.floor(ms / 3.6e6), m = Math.floor((ms % 3.6e6) / 6e4);
  return h > 0 ? `${h}h ${m}m left` : `${m}m left`;
}

/* ------------------------------------------------------------------ Motion helpers */
export function useReveal(options = {}) {
  const ref = useRef(null);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (!("IntersectionObserver" in window)) { setVisible(true); return; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setVisible(true); io.disconnect(); } },
      { threshold: options.threshold ?? 0.15, rootMargin: "0px 0px -40px 0px" });
    io.observe(el);
    return () => io.disconnect();
  }, [options.threshold]);
  return [ref, visible];
}

export function Reveal({ as: Tag = "div", delay = 0, className, children, ...props }) {
  const [ref, visible] = useReveal();
  return (
    <Tag ref={ref} className={cx("reveal", visible && "is-visible", className)} style={{ transitionDelay: `${delay}ms` }} {...props}>
      {children}
    </Tag>
  );
}

export function CountUp({ value, decimals = 0, duration = 1200, suffix = "", prefix = "" }) {
  const [ref, visible] = useReveal({ threshold: 0.4 });
  const [n, setN] = useState(0);
  const num = typeof value === "number" ? value : parseFloat(value);
  useEffect(() => {
    if (!visible || Number.isNaN(num)) return;
    let raf, start;
    const tick = (t) => {
      start ??= t;
      const p = Math.min(1, (t - start) / duration);
      setN(num * (1 - Math.pow(1 - p, 3)));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [visible, num, duration]);
  if (Number.isNaN(num)) return <span>{value}</span>;
  return <span ref={ref} className="tabular-nums">{prefix}{n.toFixed(decimals)}{suffix}</span>;
}

/** Card that lights up under the cursor. */
export function SpotlightCard({ className, children, as: Tag = "div", ...props }) {
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    e.currentTarget.style.setProperty("--mx", `${e.clientX - r.left}px`);
    e.currentTarget.style.setProperty("--my", `${e.clientY - r.top}px`);
  };
  return <Tag onMouseMove={onMove} className={cx("spotlight", className)} {...props}>{children}</Tag>;
}

// Solid pastel tiles (no gradients).
const STAT_TONES = {
  brand: "bg-sky-soft", green: "bg-mint-soft", amber: "bg-butter-soft", violet: "bg-lilac-soft", sky: "bg-sky-soft", lime: "bg-lime-soft", peach: "bg-peach-soft",
};
export function StatCard({ label, value, icon: Icon, tone = "brand", hint, decimals = 0 }) {
  const numeric = typeof value === "number" || (typeof value === "string" && value !== "" && !Number.isNaN(Number(value)));
  return (
    <div className={cx("group relative overflow-hidden rounded-[20px] border border-transparent p-5 transition duration-300 hover:-translate-y-0.5 hover:border-ink hover:shadow-hard", STAT_TONES[tone])}>
      <div className="relative flex items-start justify-between gap-2">
        <div className="text-[12px] font-semibold text-zinc-700">{label}</div>
        {Icon && <div className="rounded-full border border-ink/10 bg-white p-1.5 text-ink transition group-hover:rotate-12"><Icon className="h-4 w-4" /></div>}
      </div>
      <div className="relative mt-3 font-display text-4xl font-bold text-ink">
        {numeric ? <CountUp value={Number(value)} decimals={decimals} duration={800} /> : value}
      </div>
      {hint && <div className="relative mt-1 text-xs text-zinc-600">{hint}</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ Toasts */
const ToastCtx = createContext({ toast: () => {} });
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const dismiss = useCallback((id) => setItems((xs) => xs.filter((x) => x.id !== id)), []);
  const toast = useCallback((message, { type = "success", title, duration = 4000 } = {}) => {
    const id = Math.random().toString(36).slice(2);
    setItems((xs) => [...xs.slice(-3), { id, message, type, title, duration }]);
    setTimeout(() => dismiss(id), duration);
  }, [dismiss]);
  return (
    <ToastCtx.Provider value={{ toast }}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-[min(380px,calc(100vw-2rem))] flex-col gap-2" aria-live="polite">
        {items.map((t) => {
          const [style, Icon] = alertStyles[t.type] || alertStyles.info;
          return (
            <div key={t.id} className="pointer-events-auto relative animate-toast-in overflow-hidden rounded-2xl border border-ink bg-white shadow-hard">
              <div className="flex gap-3 px-4 py-3">
                <div className={cx("mt-0.5 rounded-full border p-1", style)}><Icon className="h-3.5 w-3.5" /></div>
                <div className="min-w-0 flex-1 text-sm">
                  {t.title && <div className="font-semibold text-ink">{t.title}</div>}
                  <div className="text-zinc-600">{t.message}</div>
                </div>
                <button onClick={() => dismiss(t.id)} className="self-start rounded p-0.5 text-zinc-400 hover:bg-cream-100 hover:text-zinc-700" aria-label="Dismiss"><X className="h-4 w-4" /></button>
              </div>
              <div className="h-1 origin-left animate-progress bg-lime" style={{ animationDuration: `${t.duration}ms` }} />
            </div>
          );
        })}
      </div>
    </ToastCtx.Provider>
  );
}

/** Four-point star doodle used as a decorative accent. */
export function Sparkle({ className }) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path d="M12 0c.6 6.4 5.6 11.4 12 12-6.4.6-11.4 5.6-12 12-.6-6.4-5.6-11.4-12-12C6.4 11.4 11.4 6.4 12 0z" fill="currentColor" />
    </svg>
  );
}
