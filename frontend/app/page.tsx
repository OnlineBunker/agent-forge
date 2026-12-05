"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  getExamples,
  listSpecs,
  loadProviderCfg,
  saveProviderCfg,
} from "@/lib/api";
import { SpecSummary } from "@/lib/types";
import { Sparkles, ArrowRight, Cpu, History } from "lucide-react";

const PROVIDERS = ["auto", "mock", "gemini", "groq", "anthropic", "openai", "ollama"];

export default function Home() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [examples, setExamples] = useState<string[]>([]);
  const [recent, setRecent] = useState<SpecSummary[]>([]);
  const [provider, setProvider] = useState("auto");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");

  useEffect(() => {
    getExamples().then(setExamples);
    listSpecs(5).then(setRecent);
    const saved = loadProviderCfg();
    if (saved.provider) setProvider(saved.provider);
    if (saved.model) setModel(saved.model);
    if (saved.api_key) setApiKey(saved.api_key);
  }, []);

  function go() {
    if (!prompt.trim()) return;
    saveProviderCfg({ provider, model, api_key: apiKey });
    sessionStorage.setItem("forge_prompt", prompt.trim());
    router.push("/build");
  }

  return (
    <main className="relative z-10 mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-6 py-10">
      <div className="mb-3 flex items-center gap-2 rounded-full border border-forge-line px-4 py-1.5 text-xs text-forge-dim">
        <Cpu size={13} className="text-forge-ember" /> AGENT FORGE · v2.0
      </div>

      <h1 className="text-center font-display text-5xl font-extrabold leading-[1.05] sm:text-6xl">
        The agent that
        <br />
        <span className="ember-text">builds agents.</span>
      </h1>
      <p className="mt-5 max-w-md text-center text-sm text-forge-dim">
        Describe a system in plain English. Watch it design the
        architecture, agents, tools and runnable code — live.
      </p>

      <div className="glass mt-9 w-full rounded-2xl p-2">
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) go();
          }}
          placeholder="Build an AI agent that summarizes GitHub issues and sends Slack alerts for high-priority bugs…"
          className="h-32 w-full resize-none bg-transparent p-4 text-sm outline-none placeholder:text-forge-dim"
        />
        <div className="mb-2 grid grid-cols-1 gap-2 px-2 sm:grid-cols-3">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            aria-label="LLM Provider"
            className="rounded-lg border border-forge-line bg-forge-panel px-2.5 py-1.5 text-xs text-gray-200 outline-none focus:border-forge-ember"
          >
            {PROVIDERS.map((p) => (
              <option key={p} value={p}>
                provider: {p}
              </option>
            ))}
          </select>
          <input
            value={model}
            onChange={(e) => setModel(e.target.value)}
            placeholder="model (optional)"
            className="rounded-lg border border-forge-line bg-forge-panel px-2.5 py-1.5 text-xs text-gray-200 outline-none placeholder:text-forge-dim focus:border-forge-ember"
          />
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="BYOK API key (session only)"
            className="rounded-lg border border-forge-line bg-forge-panel px-2.5 py-1.5 text-xs text-gray-200 outline-none placeholder:text-forge-dim focus:border-forge-ember"
          />
        </div>
        <button
          onClick={go}
          className="group flex w-full items-center justify-center gap-2 rounded-xl bg-forge-ember py-3.5 font-display font-bold text-black transition hover:bg-forge-molten"
        >
          <Sparkles size={17} /> Forge the system
          <ArrowRight
            size={17}
            className="transition group-hover:translate-x-1"
          />
        </button>
      </div>

      <div className="mt-7 flex flex-wrap justify-center gap-2">
        {examples.map((ex, i) => (
          <button
            key={i}
            onClick={() => setPrompt(ex)}
            className="rounded-full border border-forge-line px-3 py-1.5 text-left text-[11px] text-forge-dim transition hover:border-forge-ember hover:text-forge-molten"
          >
            {ex.length > 54 ? ex.slice(0, 54) + "…" : ex}
          </button>
        ))}
      </div>

      {recent.length > 0 && (
        <div className="mt-7 w-full rounded-xl border border-forge-line bg-forge-panel/40 p-3">
          <div className="mb-2 flex items-center gap-1.5 text-[11px] uppercase tracking-wider text-forge-dim">
            <History size={12} className="text-forge-cyan" /> Recent runs
          </div>
          <div className="flex flex-wrap gap-2">
            {recent.map((r) => (
              <Link
                key={r.id}
                href={`/build?id=${encodeURIComponent(r.id)}`}
                className="max-w-xs truncate rounded-lg border border-forge-line px-2.5 py-1 text-[11px] text-gray-300 hover:border-forge-cyan hover:text-forge-cyan"
              >
                {r.prompt}
              </Link>
            ))}
          </div>
        </div>
      )}

      <p className="mt-8 text-[11px] text-forge-dim">
        ⌘/Ctrl + Enter to run · runs fully offline in demo mode
      </p>
    </main>
  );
}
