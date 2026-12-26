import {
  Briefcase, CalendarDays, ChevronRight, FilePlus2, Home, LayoutDashboard, LogOut, Menu, Plus, Settings, Shield, Sparkles, UserCog, X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { homeFor, useAuth } from "../context/AuthContext";
import { Button, cx, PageLoader } from "./ui";

export function Logo({ to = "/", light }) {
  return (
    <Link to={to} className={cx("group flex items-center gap-2 font-display text-[16px] font-bold tracking-tight transition-colors", light ? "text-white" : "text-zinc-900")}>
      <span className="relative flex h-8 w-8 items-center justify-center overflow-hidden rounded-[10px] bg-brand-600 shadow-hard-sm ring-1 ring-ink transition-transform duration-300 group-hover:rotate-[-6deg] group-hover:scale-105">
        <svg viewBox="0 0 32 32" className="h-5 w-5"><path d="M11 23V9h6.2a4.6 4.6 0 0 1 0 9.2H11" fill="none" stroke="#fff" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" /><circle cx="22.5" cy="22.5" r="2.6" fill="#D9F56B" /></svg>
      </span>
      PitchScreen
    </Link>
  );
}

const NAV = {
  founder: [
    { to: "/founder", label: "My pitches", icon: LayoutDashboard, end: true },
    { to: "/founder/new", label: "Submit a pitch", icon: FilePlus2 },
    { to: "/founder/meetings", label: "Meetings", icon: CalendarDays },
  ],
  investor: [
    { to: "/investor", label: "Deal flow", icon: Briefcase, end: true },
    { to: "/investor/meetings", label: "Meetings", icon: CalendarDays },
    { to: "/investor/profile", label: "Investment profile", icon: UserCog },
  ],
  admin: [
    { to: "/admin", label: "Platform settings", icon: Settings, end: true },
    { to: "/founder", label: "All pitches", icon: LayoutDashboard },
  ],
};

const CRUMBS = [
  [/^\/founder\/new/, "Submit a pitch"], [/^\/founder\/pitches\/.+\/resubmit/, "Resubmit"], [/^\/founder\/pitches\//, "Pitch report"],
  [/^\/founder\/meetings/, "Meetings"], [/^\/founder$/, "My pitches"], [/^\/investor\/pitches\//, "Pitch review"],
  [/^\/investor\/meetings/, "Meetings"], [/^\/investor\/profile/, "Investment profile"], [/^\/investor$/, "Deal flow"], [/^\/admin/, "Platform settings"],
];

export function RequireAuth({ roles }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div className="mx-auto max-w-6xl p-10"><PageLoader /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname)}`} replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user)} replace />;
  return <Outlet />;
}

const initials = (name) => name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();

function UserMenu({ user, logout }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return;
    const close = (e) => !ref.current?.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  return (
    <div ref={ref} className="relative">
      <button onClick={() => setOpen(!open)} aria-haspopup="menu" aria-expanded={open}
        className="flex items-center gap-2 rounded-full border border-cream-300 bg-white py-1 pl-1 pr-3 text-sm transition hover:border-ink">
        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-butter text-[11px] font-bold text-ink">{initials(user.full_name)}</span>
        <span className="hidden max-w-[140px] truncate font-medium text-zinc-800 sm:block">{user.full_name.split(" ")[0]}</span>
      </button>
      {open && (
        <div role="menu" className="absolute right-0 top-11 z-50 w-60 animate-scale-in overflow-hidden rounded-2xl border border-ink bg-white shadow-hard">
          <div className="border-b border-cream-200 px-4 py-3">
            <div className="truncate text-sm font-semibold text-zinc-900">{user.full_name}</div>
            <div className="truncate text-xs text-zinc-500">{user.email}</div>
            <span className="mt-2 inline-flex items-center gap-1 rounded-full bg-lime px-2 py-0.5 text-[11px] font-semibold capitalize text-ink">
              {user.role === "admin" && <Shield className="h-3 w-3" />}{user.role}
            </span>
          </div>
          <div className="p-1">
            <Link to="/" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-zinc-700 hover:bg-cream-100"><Home className="h-4 w-4 text-zinc-400" /> Home page</Link>
            {user.role === "investor" && <Link to="/investor/profile" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm text-zinc-700 hover:bg-cream-100"><UserCog className="h-4 w-4 text-zinc-400" /> Investment profile</Link>}
            <button onClick={logout} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-600 hover:bg-red-50"><LogOut className="h-4 w-4" /> Sign out</button>
          </div>
        </div>
      )}
    </div>
  );
}

export function AppShell() {
  const { user, logout } = useAuth();
  const loc = useLocation();
  const [open, setOpen] = useState(false);
  const items = NAV[user.role] || [];
  const crumb = CRUMBS.find(([re]) => re.test(loc.pathname))?.[1];

  useEffect(() => { setOpen(false); window.scrollTo(0, 0); }, [loc.pathname]);

  const nav = (
    <nav className="flex flex-1 flex-col gap-1">
      <div className="mb-1 px-3 text-[11px] font-semibold text-zinc-500">Workspace</div>
      {items.map((it) => (
        <NavLink key={it.to} to={it.to} end={it.end}
          className={({ isActive }) => cx("group relative flex items-center gap-3 rounded-full px-3.5 py-2.5 text-sm font-semibold transition-all",
            isActive ? "bg-ink text-white" : "text-zinc-600 hover:bg-cream-100 hover:text-ink")}>
          {({ isActive }) => (
            <>
              <it.icon className={cx("h-[18px] w-[18px] transition", isActive ? "text-lime" : "text-zinc-500 group-hover:text-ink")} />
              {it.label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );

  const helpCard = user.role === "founder" && (
    <div className="relative overflow-hidden rounded-[20px] border border-ink bg-butter p-4 shadow-hard-sm">
      <Sparkles className="relative h-5 w-5 text-ink" />
      <div className="relative mt-2 text-sm font-bold text-ink">Improve your score</div>
      <p className="relative mt-1 text-xs leading-relaxed text-ink/70">Specific numbers and sources in your answers raise claim reliability.</p>
      <Link to="/founder/new" className="relative mt-3 inline-flex items-center gap-1 text-xs font-bold text-ink underline decoration-2 underline-offset-2">New pitch <ChevronRight className="h-3 w-3" /></Link>
    </div>
  );

  const sidebar = (
    <>
      <div className="px-2"><Logo to={homeFor(user)} /></div>
      {nav}
      {helpCard}
      <div className="flex items-center gap-3 border-t border-cream-200 px-1 pt-4">
        <div className="flex h-9 w-9 items-center justify-center rounded-full border border-ink bg-butter text-xs font-bold text-ink">{initials(user.full_name)}</div>
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold text-ink">{user.full_name}</div>
          <div className="flex items-center gap-1 text-xs capitalize text-zinc-500">{user.role === "admin" && <Shield className="h-3 w-3" />}{user.role}</div>
        </div>
        <button onClick={logout} title="Sign out" aria-label="Sign out" className="rounded-full p-2 text-zinc-500 transition hover:bg-cream-100 hover:text-ink"><LogOut className="h-4 w-4" /></button>
      </div>
    </>
  );

  return (
    <div className="min-h-screen bg-cream lg:flex">
      <aside className="relative hidden w-64 shrink-0 flex-col gap-7 border-r border-cream-200 bg-white px-4 py-6 lg:sticky lg:top-0 lg:flex lg:h-screen">
        <div className="relative flex h-full flex-col gap-7">{sidebar}</div>
      </aside>

      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-ink/30 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 flex h-full w-72 animate-slide-up flex-col gap-7 border-r border-ink bg-white px-4 py-6 shadow-hard">
            <button onClick={() => setOpen(false)} aria-label="Close menu" className="absolute right-3 top-5 rounded-full p-1.5 text-zinc-500 hover:bg-cream-100"><X className="h-5 w-5" /></button>
            {sidebar}
          </aside>
        </div>
      )}

      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 border-b border-cream-200 bg-cream/85 backdrop-blur-xl">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-10">
            <div className="flex min-w-0 items-center gap-3">
              <button onClick={() => setOpen(true)} aria-label="Open menu" className="rounded-lg p-1.5 text-zinc-600 hover:bg-cream-100 lg:hidden"><Menu className="h-5 w-5" /></button>
              <div className="lg:hidden"><Logo to={homeFor(user)} /></div>
              <div className="hidden min-w-0 items-center gap-1.5 text-sm lg:flex">
                <Link to={homeFor(user)} className="capitalize text-zinc-500 hover:text-zinc-900">{user.role}</Link>
                {crumb && <><ChevronRight className="h-3.5 w-3.5 text-zinc-300" /><span className="truncate font-medium text-zinc-900">{crumb}</span></>}
              </div>
            </div>
            <div className="flex items-center gap-2">
              {user.role === "founder" && !["/founder", "/founder/new"].includes(loc.pathname) && (
                <Link to="/founder/new" className="hidden sm:block"><Button size="sm" icon={Plus}>New pitch</Button></Link>
              )}
              <UserMenu user={user} logout={logout} />
            </div>
          </div>
        </header>
        <main>
          <div key={loc.pathname} className="mx-auto max-w-6xl animate-slide-up px-4 py-6 sm:px-6 lg:px-10 lg:py-10">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}
