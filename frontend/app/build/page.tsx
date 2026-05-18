"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { streamGenerate, exportUrl } from "@/lib/api";
import { Spec } from "@/lib/types";
import WorkflowGraph from "@/components/WorkflowGraph";
import AgentCards from "@/components/AgentCards";
import CodePanel from "@/components/CodePanel";
import Terminal from "@/components/Terminal";
import StageProgress from "@/components/StageProgress";
import { Download, RotateCcw, Boxes } from "lucide-react";

type Tab = "agents" | "tools" | "memory";

export default function Build() {
  const router = useRouter();
  const [spec, setSpec] = useState<Spec>({});
  const [status, setStatus] = useState<Record<string, any>>({});
  const [tab, setTab] = useState<Tab>("agents");
  const [activeAgent, setActiveAgent] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const prompt = sessionStorage.getItem("forge_prompt");
    if (!prompt) {
      router.push("/");
      return;
    }
    setSpec({ prompt });
    streamGenerate(prompt, (ev) => {
      if (ev.stage === "stored" && ev.id) {
        setSpec((s) => ({ ...s, id: ev.id }));
        return;
      }
      setStatus((p) => ({ ...p, [ev.stage]: ev.status }));
      if (ev.status === "complete" && ev.data) {
        setSpec((s) => ({ ...s, ...ev.data }));
      }
    }).catch(() =>
      setStatus((p) => ({ ...p, error: "Backend unreachable" }))
    );
  }, [router]);

  const agentByNode = (name: string) =>
    spec.agents?.find((a) => a.name === name)?.id || null;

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
          <button
            onClick={() => router.push("/")}
            className="flex items-center gap-1.5 rounded-lg border border-forge-line px-3 py-1.5 text-xs text-forge-dim hover:text-white"
          >
            <RotateCcw size={13} /> New
          </button>
          <a
            href={spec.id ? exportUrl(spec.id, "zip") : "#"}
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
        <StageProgress status={status} />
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
            <CodePanel code={spec.code} />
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
