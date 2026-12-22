import {
  Activity,
  Braces,
  ArrowLeft,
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
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/empty-state";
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
  { path: "/", title: "Overview", icon: House },
  { path: "/analyzer", title: "SQL Analyzer", icon: Braces },
  { path: "/database", title: "Database", icon: Database },
  { path: "/benchmarks", title: "API Benchmark", icon: Network },
  { path: "/lab", title: "Performance Lab", icon: FlaskConical, day: 8, description: "Recreate supported schema in an isolated disposable database." },
  {
    path: "/traces",
    title: "Traces",
    icon: Activity,
    description: "Inspect individual requests and their SQL queries.",
  },
  {
    path: "/scale-lab",
    title: "Scale Lab",
    icon: ChartNoAxesCombined,
    description: "Generate bounded datasets and measure a repeatable workload.",
  },
  {
    path: "/experiments",
    title: "Experiments",
    icon: FlaskConical,
    description:
      "Compare controlled changes using the same workload and dataset.",
  },
  {
    path: "/baselines",
    title: "Baselines",
    icon: GitCompareArrows,
    day: 13,
    description: "Save compatible runs and review performance changes.",
  },
];

export function App() {
  const { pathname } = useLocation();
  const current = navigation.find((item) => item.path === pathname);
  return (
    <div className={(pathname==="/benchmarks"?"benchmark-theme bg-background text-foreground ":"")+"min-h-screen lg:grid lg:grid-cols-[232px_minmax(0,1fr)]"}>
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-primary px-4 py-3 text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4"
      >
        Skip to content
      </a>
      <aside className="border-b bg-card lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-r lg:border-b-0">
        <Link
          to="/"
          aria-label="QueryFlight overview"
          className="flex h-20 items-center gap-3 px-6"
        >
          <span className="rounded-lg bg-primary p-2 text-white">
            <Plane size={20} aria-hidden="true" />
          </span>
          <span className="text-lg font-semibold tracking-tight">
            QueryFlight
          </span>
        </Link>
        <div className="hidden px-6 pb-4 pt-5 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground lg:block">
          Workspace
        </div>
        <nav
          aria-label="Main navigation"
          className="grid grid-cols-3 gap-1 px-3 pb-3 sm:grid-cols-4 lg:flex lg:flex-col lg:px-4"
        >
          {navigation.map(({ path, title, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end
              className={({ isActive }) =>
                cn(
                  "flex items-center justify-center gap-2 rounded-md px-2 py-3 text-xs font-medium transition-colors hover:bg-muted lg:justify-start lg:px-3 lg:text-sm",
                  isActive
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground",
                )
              }
            >
              <Icon size={17} aria-hidden="true" />
              {title}
            </NavLink>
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
            v0.1.0 / database integration
          </p>
        </div>
      </aside>
      <div className="min-w-0">
        <header className="flex h-16 items-center justify-between gap-4 border-b bg-card px-5 sm:px-10">
          <p className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="hidden sm:inline">Workspace</span>
            <span className="hidden text-border sm:inline">/</span>
            <span className="font-medium text-foreground">
              {current?.title ?? "Page not found"}
            </span>
          </p>
          <div className="flex items-center gap-4">
            <span className="rounded-md border px-2 py-1 font-mono text-[10px] text-muted-foreground">
              LOCAL DEMO
            </span>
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
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/analyzer" element={<Analyzer />} />
            <Route path="/database" element={<DatabaseExplorer />} />
            <Route path="/benchmarks" element={<ApiBenchmark />} />
            <Route path="/scale-lab" element={<ScaleLab />} />
            <Route path="/experiments" element={<Experiments />} />
            <Route path="/lab" element={<PerformanceLab />} />
            <Route path="/traces" element={<Explorer />} />
            {navigation
              .filter((item) => item.day)
              .map(({ path, title, icon, day, description }) => (
                <Route
                  key={path}
                  path={path}
                  element={
                    <>
                      <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground">
                        Planned · Day {day}
                      </p>
                      <h1 className="text-3xl font-semibold tracking-tight">
                        {title}
                      </h1>
                      <p className="mt-3 text-sm leading-6 text-muted-foreground">
                        {description}
                      </p>
                      <section className="mt-8 rounded-lg border bg-card">
                        <EmptyState
                          icon={icon}
                          title={`${title} is not implemented yet`}
                        >
                          <p>
                            The foundation includes the local shop and service
                            health checks. This capability is scheduled for a
                            later milestone.
                          </p>
                          <Button asChild variant="outline" className="mt-6">
                            <Link to="/">
                              <ArrowLeft aria-hidden="true" />
                              Back to overview
                            </Link>
                          </Button>
                        </EmptyState>
                      </section>
                    </>
                  }
                />
              ))}
            <Route
              path="*"
              element={
                <EmptyState icon={Gauge} title="Page not found">
                  <Link to="/" className="text-primary underline">
                    Return to overview
                  </Link>
                </EmptyState>
              }
            />
          </Routes>
          <footer className="mt-10 flex flex-wrap justify-between gap-2 border-t pt-5 text-xs text-muted-foreground">
            <span>QueryFlight · Local-first API & SQL Performance Lab</span>
            <span>API Benchmark / Day 12</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
