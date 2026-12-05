"use client";
import { Suspense, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  compileSpec,
  exportUrl,
  getSpec,
  listSpecs,
  loadProviderCfg,
  streamGenerate,
  streamRefine,
} from "@/lib/api";
import {
  FrameworkTarget,
  Spec,
  SpecSummary,
  StreamEvent,
} from "@/lib/types";
import WorkflowGraph from "@/components/WorkflowGraph";
import AgentCards from "@/components/AgentCards";
import CodePanel from "@/components/CodePanel";
import Terminal from "@/components/Terminal";
import StageProgress from "@/components/StageProgress";
import { Download, RotateCcw, Boxes, Sparkles } from "lucide-react";

type Tab = "agents" | "tools" | "memory";

const TARGETS: { id: FrameworkTarget; label: string }[] = [
  { id: "langgraph", label: "LangGraph" },
  { id: "crewai", label: "CrewAI" },
  { id: "openai_agents", label: "OpenAI Agents" },
  { id: "google_adk", label: "Google ADK" },
];

function BuildContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const id = searchParams.get("id");
  const [spec, setSpec] = useState<Spec>({});
  const [status, setStatus] = useState<Record<string, any>>({});
  const [warnings, setWarnings] = useState<string[]>([]);
  const [tab, setTab] = useState<Tab>("agents");
  const [activeAgent, setActiveAgent] = useState<string | null>(null);
  const [refineText, setRefineText] = useState("");
  const [refining, setRefining] = useState(false);
  const [target, setTarget] = useState<FrameworkTarget>("langgraph");
  const [history, setHistory] = useState<SpecSummary[]>([]);
  const agentsRef = useRef(spec.agents);
  agentsRef.current = spec.agents;
  const loadedIdRef = useRef<string | null>(null);
  const refineCtrlRef = useRef<AbortController | null>(null);

  const handleStreamEvent = (ev: StreamEvent) => {
    if (ev.stage === "stored" && ev.id) {
      loadedIdRef.current = ev.id;
      setSpec((s) => ({ ...s, id: ev.id }));
      setTarget("langgraph");
      window.history.replaceState(null, "", `/build?id=${ev.id}`);
      listSpecs(10).then(setHistory);
      return;
    }
    if (ev.stage === "error") {
      setStatus((p) => ({ ...p, error: ev.error || "Generation failed" }));
      return;
    }
    setStatus((p) => ({ ...p, [ev.stage]: ev.status }));
    if (ev.warning) {
      setWarnings((w) => [...w, `${ev.stage}: ${ev.warning}`]);
    }
    if (ev.status === "complete" && ev.data) {
      setSpec((s) => ({ ...s, ...ev.data }));
    }
  };

  useEffect(() => {
    listSpecs(10).then(setHistory);
    return () => refineCtrlRef.current?.abort();
  }, []);

  useEffect(() => {
    if (id && loadedIdRef.current === id) return;
    const ctrl = new AbortController();

    if (id) {
      setStatus({});
      setWarnings([]);
      setTarget("langgraph");
      getSpec(id, ctrl.signal)
        .then((s) => {
          loadedIdRef.current = id;
          setSpec(s);
          setStatus({
            plan: "complete",
            codegen: "complete",
            simlog: "complete",
            done: "complete",
          });
        })
        .catch((err) => {
          if (err?.name === "AbortError") return;
          setStatus({ error: err?.message || "Failed to load spec" });
        });
      return () => ctrl.abort();
    }

    const prompt = sessionStorage.getItem("forge_prompt");
    if (!prompt) {
      router.push("/");
      return;
    }
    setSpec({ prompt });
    setStatus({});
    setWarnings([]);
    streamGenerate(
      prompt,
      handleStreamEvent,
      ctrl.signal,
      loadProviderCfg()
    ).catch((err) => {
      if (err?.name === "AbortError") return;
      setStatus((p) => ({ ...p, error: err?.message || "Backend unreachable" }));
    });
    return () => ctrl.abort();
  }, [router, id]);

  async function onRefine(e: React.FormEvent) {
    e.preventDefault();
    const inst = refineText.trim();
    if (!inst || !spec.id || refining) return;
    refineCtrlRef.current?.abort();
    const ctrl = new AbortController();
    refineCtrlRef.current = ctrl;
    setRefining(true);
    setStatus({});
    setWarnings([]);
    try {
      await streamRefine(
        spec.id,
        inst,
        handleStreamEvent,
        ctrl.signal,
        loadProviderCfg()
      );
      setRefineText("");
    } catch (err: any) {
      if (err?.name !== "AbortError") {
        setStatus((p) => ({ ...p, error: err?.message || "Refinement failed" }));
      }
    } finally {
      setRefining(false);
    }
  }

  async function onTargetChange(next: FrameworkTarget) {
    setTarget(next);
    if (!spec.id) return;
    try {
      const compiled = await compileSpec(spec.id, next);
      setSpec((s) => ({
        ...s,
        code: compiled.code,
        files: s.files ? { ...s.files, "agent.py": compiled.code } : undefined,
      }));
    } catch (err: any) {
      setStatus((p) => ({ ...p, error: err?.message || "Compilation failed" }));
    }
  }

  const agentByNode = (name: string) =>
    agentsRef.current?.find((a) => a.name === name)?.id || null;

  return (
    <main className="relative z-10 flex h-screen flex-col">
      {/* top bar */}
      <header className="flex items-center justify-between border-b border-forge-line px-5 py-3">
        <div className="flex items-center gap-3">
          <Boxes size={18} className="text-forge-ember" />
          <span className="font-display text-sm font-bold">
            AGENT FORGE
          </span>
          <span className="hidden max-w-md truncate text-xs text-forge-dim sm:block">
            “{spec.prompt}”
          </span>
        </div>
        <div className="flex items-center gap-2">
          {history.length > 0 && (
            <select
              value={spec.id || ""}
              aria-label="Run history"
              onChange={(e) => {
                if (e.target.value) {
                  router.push(`/build?id=${encodeURIComponent(e.target.value)}`);
                }
              }}
              className="hidden max-w-[180px] rounded-lg border border-forge-line bg-forge-panel px-2.5 py-1.5 text-xs text-gray-300 outline-none sm:block"
            >
              <option value="" disabled>
                History ({history.length})
              </option>
              {history.map((h) => (
                <option key={h.id} value={h.id}>
                  {h.prompt.slice(0, 36)}
                </option>
              ))}
            </select>
          )}
          <select
            value={target}
            aria-label="Export framework"
            disabled={!spec.id}
            onChange={(e) => onTargetChange(e.target.value as FrameworkTarget)}
            className="rounded-lg border border-forge-line bg-forge-panel px-2.5 py-1.5 text-xs text-gray-200 outline-none focus:border-forge-ember disabled:opacity-50"
          >
            {TARGETS.map((t) => (
              <option key={t.id} value={t.id}>
                {t.label}
              </option>
            ))}
          </select>
          <button
            onClick={() => router.push("/")}
            className="flex items-center gap-1.5 rounded-lg border border-forge-line px-3 py-1.5 text-xs text-forge-dim hover:text-white"
          >
            <RotateCcw size={13} /> New
          </button>
          <a
            href={spec.id ? exportUrl(spec.id, "zip", target) : "#"}
            aria-disabled={!spec.id}
            onClick={(e) => {
              if (!spec.id) e.preventDefault();
            }}
            className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold ${
              spec.id
                ? "bg-forge-ember text-black hover:bg-forge-molten"
                : "cursor-not-allowed bg-forge-panel text-forge-dim"
            }`}
          >
            <Download size={13} /> Export .zip
          </a>
        </div>
      </header>

      <div className="border-b border-forge-line px-5 py-2.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <StageProgress status={status} />
            {spec.telemetry && (
              <span className="rounded border border-forge-line bg-forge-panel px-2 py-0.5 font-mono text-[10px] text-forge-cyan">
                {spec.telemetry.provider} · {spec.telemetry.total_ms}ms · ~
                {spec.telemetry.total_tokens} tok · $
                {spec.telemetry.est_cost_usd.toFixed(4)}
              </span>
            )}
          </div>
          <form onSubmit={onRefine} className="flex min-w-[260px] flex-1 max-w-md items-center gap-2">
            <input
              value={refineText}
              onChange={(e) => setRefineText(e.target.value)}
              disabled={!spec.id || refining}
              placeholder="Refine system… (e.g. add human approval gate)"
              className="w-full rounded-lg border border-forge-line bg-forge-panel px-3 py-1 text-xs text-white outline-none placeholder:text-forge-dim focus:border-forge-ember disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!spec.id || refining || !refineText.trim()}
              className="flex shrink-0 items-center gap-1 rounded-lg bg-forge-ember px-3 py-1 text-xs font-bold text-black hover:bg-forge-molten disabled:cursor-not-allowed disabled:bg-forge-panel disabled:text-forge-dim"
            >
              <Sparkles size={12} /> {refining ? "Refining…" : "Refine"}
            </button>
          </form>
        </div>
        {status.error && (
          <p className="mt-2 rounded bg-red-500/10 px-3 py-1.5 text-xs text-red-400">
            {status.error}
          </p>
        )}
        {warnings.length > 0 && (
          <p className="mt-2 rounded bg-amber-500/10 px-3 py-1.5 text-xs text-forge-molten">
            Fell back to offline mock: {warnings.join(" | ")}
          </p>
        )}
      </div>

      {/* 4-pane grid */}
      <div className="grid flex-1 grid-cols-12 overflow-hidden">
        {/* left: tabs */}
        <aside className="col-span-3 overflow-y-auto border-r border-forge-line p-3">
          <div className="mb-3 flex gap-1 text-[11px]">
            {(["agents", "tools", "memory"] as Tab[]).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`rounded-md px-2.5 py-1 uppercase tracking-wide ${
                  tab === t
                    ? "bg-forge-ember/15 text-forge-molten"
                    : "text-forge-dim hover:text-white"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          {tab === "agents" && <AgentCards agents={spec.agents} />}
          {tab === "tools" && (
            <div className="space-y-2">
              {spec.tools?.map((t) => (
                <div
                  key={t.id}
                  className="glass animate-pop rounded-lg p-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-display text-sm font-bold text-white">
                      {t.name}
                    </span>
                    <span className="rounded bg-forge-panel px-1.5 py-0.5 text-[9px] text-forge-cyan">
                      {t.type}
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-gray-400">
                    {t.description}
                  </p>
                  <p className="mt-1.5 text-[10px] italic text-forge-dim">
                    ↳ {t.rationale}
                  </p>
                </div>
              )) || (
                <p className="text-xs text-forge-dim">
                  Selecting tools…
                </p>
              )}
            </div>
          )}
          {tab === "memory" && (
            <div className="glass rounded-lg p-3">
              <p className="mb-2 text-[11px] text-forge-dim">
                type: {spec.memory?.type || "—"}
              </p>
              {spec.memory?.schema?.map((m) => (
                <div
                  key={m.key}
                  className="mb-1.5 flex items-center justify-between rounded bg-forge-panel px-2 py-1.5 text-[11px]"
                >
                  <span className="text-forge-molten">{m.key}</span>
                  <span className="text-forge-dim">{m.type}</span>
                  <span className="text-forge-cyan">
                    ⇠ {m.writtenBy}
                  </span>
                </div>
              )) || (
                <p className="text-xs text-forge-dim">
                  Designing state…
                </p>
              )}
            </div>
          )}
        </aside>

        {/* center: graph */}
        <section className="col-span-5 border-r border-forge-line">
          <WorkflowGraph
            workflow={spec.workflow}
            activeAgentId={activeAgent}
          />
        </section>

        {/* right: code over terminal */}
        <section className="col-span-4 flex min-h-0 flex-col">
          <div className="min-h-0 flex-1 border-b border-forge-line">
            <CodePanel code={spec.code} files={spec.files} />
          </div>
          <div className="min-h-0 flex-1">
            <Terminal
              sim={spec.simulation}
              onAgent={(n) => setActiveAgent(agentByNode(n))}
            />
          </div>
        </section>
      </div>
    </main>
  );
}

export default function Build() {
  return (
    <Suspense fallback={null}>
      <BuildContent />
    </Suspense>
  );
}
