import { Fragment } from "react";
import { Hub, Settings, Guidance, StorageNotice } from "./pages/guide";
import {
  Activity,
  Library,
  Moon,
  Sun,
  Braces,
  ArrowUpRight,
  ChartNoAxesCombined,
  Database,
  FlaskConical,
  Gauge,
  Network,
  GitCompareArrows,
  House,
  Plane,
  ShieldCheck,
} from "lucide-react";
import { useLayoutEffect, useState } from "react";
import { Theme } from "@/lib/theme";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Baselines } from "@/pages/baselines";
import { EmptyState } from "@/components/empty-state";
import { Collections } from "@/pages/collections";
import { ApiBenchmark } from "@/pages/api-benchmark";
import { ScaleLab } from "@/pages/scale-lab";
import { Experiments } from "@/pages/experiments";
import { Analyzer } from "@/pages/analyzer";
import { Overview } from "@/pages/overview";
import { Explorer } from "@/pages/explorer";
import { DatabaseExplorer } from "@/pages/database";
import { PerformanceLab } from "@/pages/lab";
import { cn } from "@/lib/utils";

const navigation = [
  { path: "/", title: "Overview", icon: House, group: "Get Started" },
  { path: "/connections", title: "Connections", icon: Network },
  {
    path: "/collections",
    title: "API Collections",
    icon: Library,
    group: "API Performance",
  },
  { path: "/benchmarks", title: "API Benchmark", icon: Gauge },
  {
    path: "/database",
    title: "Database",
    icon: Database,
    group: "Database Performance",
  },
  { path: "/analyzer", title: "SQL Analyzer", icon: Braces },
  { path: "/traces", title: "Traces", icon: Activity },
  {
    path: "/lab",
    title: "Performance Lab",
    icon: FlaskConical,
    group: "Optimization",
  },
  { path: "/scale-lab", title: "Scale Lab", icon: ChartNoAxesCombined },
  { path: "/experiments", title: "Experiments", icon: FlaskConical },
  {
    path: "/baselines",
    title: "Baselines",
    icon: GitCompareArrows,
    group: "Regression Testing",
  },
  {
    path: "/settings",
    title: "Settings",
    icon: ShieldCheck,
    group: "Documentation and Settings",
  },
];

export function App() {
  const { pathname } = useLocation();
  const [theme, setTheme] = useState<"dark" | "light">(() => {
    try {
      return localStorage.getItem("qf.theme") === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  });
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("qf.theme", theme);
    } catch {
      /* private browsing */
    }
  }, [theme]);
  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    document
      .querySelector("nav [aria-current=page]")
      ?.scrollIntoView({ block: "nearest", inline: "center" });
  }, [pathname]);
  const current = navigation.find((item) => item.path === pathname);
  return (
    <Theme.Provider value={theme}>
      <div className="min-h-screen bg-background text-foreground lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
        <a
          href="#main"
          className="sr-only z-50 rounded-md bg-primary px-4 py-3 text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
        >
          Skip to content
        </a>
        <aside className="border-b bg-card lg:sticky lg:top-0 lg:flex lg:h-screen lg:overflow-y-auto lg:flex-col lg:border-r lg:border-b-0">
          <Link
            to="/"
            aria-label="QueryFlight overview"
            className="flex h-14 lg:h-20 items-center gap-3 px-6"
          >
            <span className="rounded-lg bg-primary p-2 text-primary-foreground">
              <Plane size={20} aria-hidden="true" />
            </span>
            <span className="text-lg font-semibold tracking-tight">
              QueryFlight
            </span>
          </Link>
          <nav
            aria-label="Main navigation"
            className="flex gap-1 overflow-x-auto px-3 pb-2 lg:flex-col lg:overflow-visible lg:px-4"
          >
            {navigation.map(({ path, title, icon: Icon, group }) => (
              <Fragment key={path}>
                {group && (
                  <span className="sr-only lg:not-sr-only lg:px-3 lg:pt-3 lg:text-[10px] lg:font-semibold lg:uppercase lg:tracking-wide lg:text-muted-foreground">
                    {group}
                  </span>
                )}
                <NavLink
                  key={path}
                  to={path}
                  end
                  className={({ isActive }) =>
                    cn(
                      "flex shrink-0 items-center justify-center gap-2 rounded-md px-3 py-2.5 text-xs font-medium transition-colors hover:bg-muted lg:justify-start lg:px-3 lg:text-sm",
                      isActive
                        ? "bg-accent text-accent-foreground"
                        : "text-muted-foreground",
                    )
                  }
                >
                  <Icon size={17} aria-hidden="true" />
                  {title}
                </NavLink>
              </Fragment>
            ))}
          </nav>
          <div className="mt-auto hidden p-5 lg:block">
            <div className="rounded-lg border bg-background p-4">
              <ShieldCheck
                size={18}
                className="mb-3 text-muted-foreground"
                aria-hidden="true"
              />
              <p className="text-xs font-semibold">Your machine. Your data.</p>
              <p className="mt-2 text-xs leading-5 text-muted-foreground">
                A local-first lab with a synthetic demo and no runtime AI.
              </p>
            </div>
            <p className="mt-5 px-1 font-mono text-[10px] text-muted-foreground">
              QueryFlight v1.0.0
            </p>
          </div>
        </aside>
        <div className="min-w-0">
          <header className="flex h-12 sm:h-16 items-center justify-between gap-2 border-b bg-card px-5 sm:px-10">
            <p className="flex items-center gap-2 text-xs text-muted-foreground">
              <span className="hidden sm:inline">Workspace</span>
              <span className="hidden text-border sm:inline">/</span>
              <span className="font-medium text-foreground">
                {current?.title ?? "Page not found"}
              </span>
            </p>
            <div className="flex items-center gap-4">
              <span className="hidden sm:inline rounded-md border px-2 py-1 font-mono text-[10px] text-muted-foreground">
                LOCAL
              </span>
              <button
                type="button"
                aria-label={
                  theme === "dark" ? "Use light theme" : "Use dark theme"
                }
                className="rounded-md p-2 text-muted-foreground hover:bg-muted"
                onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              >
                {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
              </button>
              <a
                className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
                href="/docs"
              >
                API docs
                <ArrowUpRight size={13} aria-hidden="true" />
              </a>
            </div>
          </header>
          <main
            id="main"
            tabIndex={-1}
            className="mx-auto max-w-[1320px] px-5 py-8 outline-none sm:px-10 sm:py-10"
          >
            <StorageNotice />
            <Guidance />
            <Routes>
              <Route path="/connections" element={<Hub />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/" element={<Overview />} />
              <Route path="/analyzer" element={<Analyzer />} />
              <Route path="/database" element={<DatabaseExplorer />} />
              <Route path="/collections" element={<Collections />} />
              <Route path="/benchmarks" element={<ApiBenchmark />} />
              <Route path="/scale-lab" element={<ScaleLab />} />
              <Route path="/experiments" element={<Experiments />} />
              <Route path="/lab" element={<PerformanceLab />} />
              <Route path="/traces" element={<Explorer />} />
              <Route path="/baselines" element={<Baselines />} />
              <Route
                path="*"
                element={
                  <EmptyState icon={Gauge} title="Page not found">
                    <Link to="/" className="text-link underline">
                      Return to overview
                    </Link>
                  </EmptyState>
                }
              />
            </Routes>
            <footer className="mt-10 flex flex-wrap justify-between gap-2 border-t pt-5 text-xs text-muted-foreground">
              <span>QueryFlight · Local-first API & SQL Performance Lab</span>
              <span>Local workspace</span>
            </footer>
          </main>
        </div>
      </div>
    </Theme.Provider>
  );
}
