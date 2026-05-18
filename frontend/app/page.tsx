"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getExamples } from "@/lib/api";
import { Sparkles, ArrowRight, Cpu } from "lucide-react";

export default function Home() {
  const router = useRouter();
  const [prompt, setPrompt] = useState("");
  const [examples, setExamples] = useState<string[]>([]);

  useEffect(() => {
    getExamples().then(setExamples);
  }, []);

  function go() {
    if (!prompt.trim()) return;
    sessionStorage.setItem("forge_prompt", prompt.trim());
    router.push("/build");
  }

  return (
    <main className="relative z-10 mx-auto flex min-h-screen max-w-3xl flex-col items-center justify-center px-6">
      <div className="mb-3 flex items-center gap-2 rounded-full border border-forge-line px-4 py-1.5 text-xs text-forge-dim">
        <Cpu size={13} className="text-forge-ember" /> AGENT FORGE · v1.0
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
      <p className="mt-8 text-[11px] text-forge-dim">
        ⌘/Ctrl + Enter to run · runs fully offline in demo mode
      </p>
    </main>
  );
}
