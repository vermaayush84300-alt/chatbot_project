"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Circle, LoaderCircle, RefreshCw, Server, XCircle } from "lucide-react";
import { API_BASE_URL } from "@/services/api";

type Provider = { provider: string; label: string; configured: boolean; status: "configured" | "not_configured"; credential_source: string };
type Registry = { providers: Provider[]; selected_provider: string; selected_model: string; fallback_provider?: string | null; fallback_model?: string | null };
type TestResult = { provider: string; model: string; status: string; validated: boolean; latency_ms: number };
const DEFAULT_MODELS: Record<string, string> = {
  openai: "gpt-4o-mini",
  gemini: "gemini-3.8-flash",
  gemini_enterprise: "gemini-4-hydrogen",
  anthropic: "claude-3-5-haiku-latest",
  groq: "llama-3.3-70b-versatile",
  openrouter: "openrouter/free",
  ollama: "qwen3:4b",
};

export function ProviderCenter() {
  const [registry, setRegistry] = useState<Registry | null>(null);
  const [selected, setSelected] = useState("openai");
  const [model, setModel] = useState("");
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<TestResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (initializeSelection = true) => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/providers`, { cache: "no-store" });
      if (!response.ok) throw new Error(`Provider registry request failed (${response.status}).`);
      const data = (await response.json()) as Registry;
      setRegistry(data);
      if (initializeSelection) {
        setSelected(data.selected_provider === "fallback" ? "openai" : data.selected_provider);
        setModel(data.selected_model || "");
      }
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load provider registry.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function testSelected() {
    setTesting(true);
    setResult(null);
    setError(null);
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/ai/providers/test`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: selected, model: model.trim() || undefined }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body?.detail?.message || body?.detail || `Provider test failed (${response.status}).`);
      setResult(body as TestResult);
      await load(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Provider test failed.");
    } finally {
      setTesting(false);
    }
  }

  const chosenProvider = registry?.providers.find((item) => item.provider === selected);

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 px-5 py-4 sm:px-6">
        <div className="flex items-start gap-3">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-700"><Server className="h-5 w-5" /></span>
          <div><h2 className="text-sm font-bold text-slate-950">AI provider connections</h2><p className="mt-1 text-xs text-slate-500">Configuration is not a connection. Run a real test request to verify a provider.</p></div>
        </div>
        <button type="button" onClick={() => void load()} className="rounded-lg border border-slate-200 p-2 text-slate-500 hover:bg-slate-50" aria-label="Refresh providers"><RefreshCw className="h-4 w-4" /></button>
      </div>
      <div className="grid gap-5 p-5 sm:p-6 lg:grid-cols-[1fr_300px]">
        <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
          {(registry?.providers ?? []).map((provider) => <button key={provider.provider} type="button" onClick={() => { setSelected(provider.provider); setModel(DEFAULT_MODELS[provider.provider] || ""); setResult(null); setError(null); }} className={`flex min-w-0 items-center gap-3 rounded-xl border p-3 text-left transition ${selected === provider.provider ? "border-blue-300 bg-blue-50/60 ring-2 ring-blue-100" : "border-slate-200 hover:border-slate-300 hover:bg-slate-50"}`}>
            <span className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${provider.configured ? "bg-emerald-50 text-emerald-600" : "bg-slate-100 text-slate-400"}`}>{provider.configured ? <CheckCircle2 className="h-4 w-4" /> : <Circle className="h-4 w-4" />}</span>
            <span className="min-w-0 flex-1"><span className="block truncate text-xs font-semibold text-slate-800">{provider.label}</span><span className="mt-0.5 block text-[11px] text-slate-500">{provider.configured ? "Configured · test required" : "Not configured"}</span></span>
          </button>)}
        </div>
        <div className="rounded-xl bg-slate-50 p-4">
          <label className="block text-[11px] font-semibold text-slate-600">Test model override <span className="font-normal text-slate-400">(optional)</span></label>
          <input value={model} onChange={(event) => setModel(event.target.value)} className="mt-1.5 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-100" placeholder="Use configured model" />
          <p className="mt-2 text-[11px] text-slate-500">{chosenProvider?.configured ? `Credential source: ${chosenProvider.credential_source}. This override is for the test request only.` : "Configure credentials on the backend to enable a live test."}</p>
          <button type="button" disabled={testing || !chosenProvider?.configured} onClick={() => void testSelected()} className="mt-3 flex w-full items-center justify-center gap-2 rounded-lg bg-slate-950 px-3 py-2.5 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40">
            {testing && <LoaderCircle className="h-3.5 w-3.5 animate-spin" />}{testing ? "Testing live connection…" : "Send real test request"}
          </button>
          {result && <div className="mt-3 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-[11px] text-emerald-800"><CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" /><span><b>Verified live:</b> {result.provider} · {result.model} · {result.latency_ms} ms</span></div>}
          {error && <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-2.5 text-[11px] text-rose-800"><XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" /><span>{error}</span></div>}
        </div>
      </div>
      <div className="border-t border-slate-100 px-5 py-3 text-[11px] text-slate-600 sm:px-6">
        {registry?.fallback_provider
          ? <>Backup chat provider: <b className="text-slate-800">{registry.fallback_provider}</b>{registry.fallback_model ? ` · ${registry.fallback_model}` : " · model not configured"}</>
          : "No backup chat provider configured. Configure one in backend/.env to let chats fail over when the primary provider is unavailable."}
      </div>
      <details className="border-t border-slate-100 px-5 py-4 sm:px-6">
        <summary className="cursor-pointer text-xs font-semibold text-blue-700 hover:text-blue-900">Configure AI providers</summary>
        <div className="mt-3 grid gap-4 text-xs leading-5 text-slate-600 md:grid-cols-2 2xl:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <h3 className="font-semibold text-slate-900">OpenAI · selected by default</h3>
            <ol className="mt-2 list-decimal space-y-1 pl-4">
              <li>Create an API key in the <a className="font-semibold text-blue-700 underline" href="https://platform.openai.com/api-keys" target="_blank" rel="noreferrer">OpenAI API dashboard</a>.</li>
              <li>Open <code className="rounded bg-white px-1">backend/.env</code> and set:</li>
            </ol>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-5 text-slate-100">{`LLM_PROVIDER=openai\nLLM_MODEL=gpt-4o-mini\nOPENAI_API_KEY=your_key_here`}</pre>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <h3 className="font-semibold text-slate-900">Google Gemini</h3>
            <ol className="mt-2 list-decimal space-y-1 pl-4">
              <li>Create a key in <a className="font-semibold text-blue-700 underline" href="https://aistudio.google.com/app/apikey" target="_blank" rel="noreferrer">Google AI Studio</a>.</li>
              <li>Set this configuration in <code className="rounded bg-white px-1">backend/.env</code>:</li>
            </ol>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-5 text-slate-100">{`LLM_PROVIDER=gemini\nLLM_MODEL=gemini-3.8-flash\nGEMINI_API_KEY=your_key_here`}</pre>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <h3 className="font-semibold text-slate-900">Gemini platform · Google Cloud ADC</h3>
            <ol className="mt-2 list-decimal space-y-1 pl-4">
              <li>Enable the Gemini platform API and billing on your Google Cloud project.</li>
              <li>In a terminal, sign in with <code className="rounded bg-white px-1">gcloud auth application-default login</code>.</li>
              <li>Set this in <code className="rounded bg-white px-1">backend/.env</code>:</li>
            </ol>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-5 text-slate-100">{`LLM_PROVIDER=gemini_enterprise\nLLM_MODEL=gemini-4-hydrogen\nGOOGLE_CLOUD_PROJECT=your_project_id\nGOOGLE_CLOUD_LOCATION=global`}</pre>
            <p className="mt-2 text-[11px] text-slate-500">Requires Google Cloud credentials and an eligible billing/quota setup; it is not an anonymous or guaranteed-free endpoint.</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
            <h3 className="font-semibold text-slate-900">OpenRouter · free models</h3>
            <ol className="mt-2 list-decimal space-y-1 pl-4">
              <li>Create a free account and key on <a className="font-semibold text-blue-700 underline" href="https://openrouter.ai/settings/keys" target="_blank" rel="noreferrer">OpenRouter API keys</a>.</li>
              <li>Set this in <code className="rounded bg-white px-1">backend/.env</code>:</li>
            </ol>
            <pre className="mt-2 overflow-x-auto rounded-lg bg-slate-900 p-3 text-[11px] leading-5 text-slate-100">{`LLM_PROVIDER=openrouter\nLLM_MODEL=openrouter/free\nOPENROUTER_API_KEY=your_key_here`}</pre>
            <p className="mt-2 text-[11px] text-slate-500">Free models have request limits and availability can vary. The test model field defaults to the free router for OpenRouter.</p>
          </div>
        </div>
        <p className="mt-3 text-[11px] text-slate-600">Replace <code className="rounded bg-slate-100 px-1">your_key_here</code> in the local backend file, save it, then restart the backend. Keep the key out of chat and browser code. Return here, refresh providers, and send the real test request. The model field only overrides that test request. For opt-in chat failover, set <code className="rounded bg-slate-100 px-1">LLM_FALLBACK_PROVIDER</code> and <code className="rounded bg-slate-100 px-1">LLM_FALLBACK_MODEL</code> in <code className="rounded bg-slate-100 px-1">backend/.env</code>, and configure that provider&apos;s key as well.</p>
      </details>
    </section>
  );
}
