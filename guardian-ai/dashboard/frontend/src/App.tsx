import { useEffect, useState } from "react";
import WebApp from "@twa-dev/sdk";
import { Shield, AlertTriangle, Activity, Sliders, Terminal, FileText } from "lucide-react";
import { apiFetch } from "./api";

type Tab = "overview" | "categories" | "antispam" | "logs" | "convai";

export default function App() {
  const [tab, setTab] = useState<Tab>("overview");
  const [overview, setOverview] = useState<any>(null);
  const [categories, setCategories] = useState<any[]>([]);
  const [antispam, setAntispam] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [logQuery, setLogQuery] = useState("");
  const [aiPrompt, setAiPrompt] = useState("");
  const [aiResponse, setAiResponse] = useState("");

  useEffect(() => {
    WebApp.ready();
    WebApp.expand();
    apiFetch("/api/overview").then(setOverview).catch(() => setOverview({ error: "Open inside Telegram Mini App." }));
  }, []);

  async function switchTab(next: Tab) {
    setTab(next);
    if (next === "categories") setCategories(await apiFetch("/api/categories"));
    if (next === "antispam") setAntispam(await apiFetch("/api/antispam"));
    if (next === "logs") setLogs(await apiFetch(`/api/logs?q=${encodeURIComponent(logQuery)}`));
  }

  async function toggleCategory(code: string, enabled: boolean) {
    await apiFetch(`/api/categories/${code}`, { method: "PATCH", body: JSON.stringify({ enabled: !enabled }) });
    setCategories(await apiFetch("/api/categories"));
  }

  async function sendConvAI() {
    if (!aiPrompt.trim()) return;
    const res: any = await apiFetch("/api/conv-ai", { method: "POST", body: JSON.stringify({ prompt: aiPrompt, confirmed: true }) });
    setAiResponse(res.result || JSON.stringify(res.proposal));
    setAiPrompt("");
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-[#0b0e14] text-slate-100">
      <aside className="w-full md:w-60 bg-[#111622] border-b md:border-r border-slate-800 p-4 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-2 text-lg font-bold text-indigo-400 mb-6"><Shield className="w-5 h-5" /> Guardian AI</div>
          <nav className="space-y-1 text-sm">
            {[
              { id: "overview", label: "Overview", icon: Activity },
              { id: "categories", label: "Categories (A–P)", icon: Sliders },
              { id: "antispam", label: "Anti-Spam", icon: AlertTriangle },
              { id: "logs", label: "Moderation Logs", icon: FileText },
              { id: "convai", label: "Conversational AI", icon: Terminal },
            ].map(({ id, label, icon: Icon }) => (
              <button key={id} onClick={() => switchTab(id as Tab)} className={`w-full flex items-center gap-2 px-3 py-2 rounded-lg ${tab === id ? "bg-indigo-600/20 text-indigo-300" : "text-slate-400 hover:bg-slate-800"}`}>
                <Icon className="w-4 h-4" /> {label}
              </button>
            ))}
          </nav>
        </div>
        <div className="mt-6 pt-4 border-t border-slate-800 text-xs text-emerald-400">● System operational</div>
      </aside>
      <main className="flex-1 p-5 space-y-6">
        {tab === "overview" && overview && !overview.error && (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-[#111622] border border-slate-800 rounded-xl p-4"><div className="text-xs text-slate-400">Community Health</div><div className="text-3xl font-bold text-emerald-400">{overview.community_health}/100</div></div>
            <div className="bg-[#111622] border border-slate-800 rounded-xl p-4"><div className="text-xs text-slate-400">Users Monitored</div><div className="text-3xl font-bold">{overview.users_monitored}</div></div>
            <div className="bg-[#111622] border border-slate-800 rounded-xl p-4"><div className="text-xs text-slate-400">Watching</div><div className="text-3xl font-bold text-amber-400">{overview.watching}</div></div>
            <div className="bg-[#111622] border border-slate-800 rounded-xl p-4"><div className="text-xs text-slate-400">Pending Reviews</div><div className="text-3xl font-bold text-rose-400">{overview.pending_reviews}</div></div>
          </div>
        )}
        {tab === "categories" && categories.map((c) => (
          <div key={c.code} className="flex items-center justify-between bg-[#111622] border border-slate-800 rounded-xl p-3">
            <span>{c.code}. {c.name} ({c.punishment_action})</span>
            <button onClick={() => toggleCategory(c.code, c.enabled)} className="px-3 py-1 rounded bg-indigo-600/20 text-xs">{c.enabled ? "Enabled" : "Disabled"}</button>
          </div>
        ))}
        {tab === "antispam" && antispam.map((m) => (
          <div key={m.module_name} className="bg-[#111622] border border-slate-800 rounded-xl p-3">{m.module_name}: {m.enabled ? "ON" : "OFF"} ({m.action})</div>
        ))}
        {tab === "logs" && logs.map((l) => (
          <div key={l.id} className="bg-[#111622] border border-slate-800 rounded-xl p-3 text-xs">#{l.id} [{l.action}] Cat {l.category}: {l.preview}</div>
        ))}
        {tab === "convai" && (
          <div className="space-y-3">
            <div className="flex gap-2">
              <input value={aiPrompt} onChange={(e) => setAiPrompt(e.target.value)} placeholder="Ask Guardian AI to update settings..." className="flex-1 bg-[#111622] border border-slate-800 rounded-lg px-3 py-2 text-sm" />
              <button onClick={sendConvAI} className="px-4 py-2 bg-indigo-600 rounded-lg text-sm">Apply</button>
            </div>
            {aiResponse && <div className="bg-[#111622] border border-slate-800 rounded-xl p-3 text-sm">{aiResponse}</div>}
          </div>
        )}
      </main>
    </div>
  );
}
