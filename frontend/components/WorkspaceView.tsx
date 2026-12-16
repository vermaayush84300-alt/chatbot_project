"use client";

import { AlertTriangle, ArrowRight, CheckCircle2, Layers, Loader2, Paperclip, Sparkles, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { ExecutionPlan, NavSection, Priority } from "@/types/planning";

interface WorkspaceViewProps {
  activePlan: ExecutionPlan | null;
  loading: boolean;
  onGenerate: (payload: {
    instruction: string;
    constraints: string[];
    priority?: Priority;
    deadline?: string;
  }) => Promise<ExecutionPlan | null>;
  onNavigate: (section: NavSection) => void;
  presetInstruction?: string;
  roomContext?: { name: string; topic: string } | null;
}

const DEMO_SCENARIOS = [
  { label: "Demo 1 · Market intelligence", instruction: "Research the overseas education market for MeetUniversity, identify five competitors, compare their positioning using verifiable sources, and prepare a concise market intelligence brief." },
  { label: "Demo 2 · Class 11 campaign", instruction: "Create a 30-day marketing campaign for MeetUniversity targeting Class 11 students, with audience assumptions, channels, sample messages, and measurable outcomes." },
  { label: "Demo 3 · Sales funnel audit", instruction: "Analyze the provided sales funnel data for MeetUniversity. Identify conversion rates and bottlenecks, state any missing data, and prepare an executive summary." },
  { label: "Demo 4 · GitHub review plan", instruction: "Create a technical review plan for a MeetUniversity GitHub repository. Identify repository evidence needed, security checks, tests, and a prioritized findings report. Do not claim repository access until it is connected." },
  { label: "Demo 5 · Recurring routine", instruction: "Design a weekly operating checklist for MeetUniversity's admissions team, with owners, due dates, dependencies, and completion criteria." },
  { label: "Demo 6 · Memory & adaptation", instruction: "Create a project knowledge brief for MeetUniversity from the information supplied in this workspace, separate confirmed facts from assumptions, and identify what should be retained as organizational memory." },
  { label: "Demo 7 · Human approval gate", instruction: "Prepare a high-impact campaign launch plan for MeetUniversity, identify external actions that require human approval, and show the review checkpoints before execution." },
];

export function WorkspaceView({ activePlan, loading, onGenerate, onNavigate, presetInstruction, roomContext }: WorkspaceViewProps) {
  const [instruction, setInstruction] = useState(DEMO_SCENARIOS[0].instruction);
  const [constraintsText, setConstraintsText] = useState("Use publicly verifiable data\nDocument key assumptions clearly");
  const [priority, setPriority] = useState<string>("auto");
  const [deadline, setDeadline] = useState("");
  const [attachment, setAttachment] = useState<{ name: string; preview: string } | null>(null);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (presetInstruction) setInstruction(presetInstruction);
  }, [presetInstruction]);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const constraints = constraintsText
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    const attachmentConstraint = attachment
      ? `CSV/TSV context from ${attachment.name} (first rows only; preview):\n${attachment.preview}`
      : null;
    const roomConstraint = roomContext?.topic
      ? `Workspace room context (${roomContext.name}): ${roomContext.topic}`
      : null;
    await onGenerate({
      instruction,
      constraints: [...constraints, ...(roomConstraint ? [roomConstraint] : []), ...(attachmentConstraint ? [attachmentConstraint] : [])],
      priority: priority === "auto" ? undefined : (priority as Priority),
      deadline: deadline.trim() || undefined,
    });
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div><h2 className="text-xs font-bold uppercase tracking-[0.14em] text-slate-600">MeetUniversity quick scenarios</h2><p className="mt-1 text-xs text-slate-500">Select a scenario to load its request into the planner.</p></div>
          <span className="text-[11px] text-slate-400">Demo inputs only · planning still uses your configured provider</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {DEMO_SCENARIOS.map((scenario) => <button key={scenario.label} type="button" onClick={() => setInstruction(scenario.instruction)} className={`rounded-lg border px-3 py-2 text-left text-xs font-medium transition ${instruction === scenario.instruction ? "border-blue-200 bg-blue-50 text-blue-800" : "border-slate-200 bg-white text-slate-700 hover:border-blue-200 hover:bg-blue-50/50"}`}>{scenario.label}</button>)}
        </div>
      </section>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold tracking-tight text-slate-950">Delegate a multi-agent goal</h1>
            <p className="text-sm text-slate-600">
              The Chief of Staff decomposes the request, assigns available specialists, validates dependencies, and waits for your approval.
            </p>
            {roomContext && <div className="mt-2 inline-flex max-w-full items-center gap-1.5 rounded-full bg-indigo-50 px-3 py-1 text-[11px] font-semibold text-indigo-700"><span>Room:</span><span className="truncate">{roomContext.name}</span>{roomContext.topic && <span className="hidden font-normal text-indigo-500 sm:inline">· topic is included in planning context</span>}</div>}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
              Natural-Language Instruction
            </label>
            <textarea
              rows={4}
              value={instruction}
              onChange={(e) => setInstruction(e.target.value)}
              placeholder="Describe the objective, deliverables, constraints, and deadline..."
              className="w-full rounded-xl border border-slate-200 bg-white p-3.5 text-sm text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-500 focus:ring-2 focus:ring-blue-500/15"
            />
          </div>

          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-3">
            <input
              ref={fileInput}
              type="file"
              accept=".csv,.tsv,text/csv,text/tab-separated-values"
              className="hidden"
              onChange={async (event) => {
                const file = event.target.files?.[0];
                setAttachmentError(null);
                if (!file) return;
                if (file.size > 1024 * 1024) {
                  setAttachment(null);
                  setAttachmentError("Choose a CSV or TSV file up to 1 MB.");
                  event.target.value = "";
                  return;
                }
                if (!/\.(csv|tsv)$/i.test(file.name)) {
                  setAttachment(null);
                  setAttachmentError("Only CSV and TSV files are supported here.");
                  event.target.value = "";
                  return;
                }
                try {
                  const preview = (await file.text()).split(/\r?\n/).filter((line) => line.trim()).slice(0, 6).join("\n").slice(0, 2000);
                  setAttachment(preview ? { name: file.name, preview } : null);
                  if (!preview) setAttachmentError("That file has no readable rows.");
                } catch {
                  setAttachment(null);
                  setAttachmentError("Could not read this file.");
                }
              }}
            />
            <div className="flex flex-wrap items-center justify-between gap-2">
              <button type="button" onClick={() => fileInput.current?.click()} className="inline-flex items-center gap-2 text-xs font-semibold text-blue-700 hover:text-blue-900">
                <Paperclip className="h-4 w-4" /> {attachment ? "Replace CSV / spreadsheet dataset" : "Attach CSV / TSV dataset"}
              </button>
              <span className="text-[11px] text-slate-500">First 6 rows (up to 2,000 characters) are added to this plan request.</span>
            </div>
            {attachment && <div className="mt-2 flex items-center justify-between gap-2 rounded-lg bg-white px-3 py-2 text-xs text-slate-700"><span className="truncate">{attachment.name} · preview ready</span><button type="button" aria-label="Remove dataset" onClick={() => { setAttachment(null); if (fileInput.current) fileInput.current.value = ""; }} className="rounded p-1 text-slate-500 hover:bg-slate-100"><X className="h-3.5 w-3.5" /></button></div>}
            {attachmentError && <p role="alert" className="mt-2 text-xs text-rose-700">{attachmentError}</p>}
            <p className="mt-1 text-[10px] text-slate-400">The file itself is not uploaded or stored; only this preview is sent with the planning request.</p>
          </div>

          <div className="grid gap-4 md:grid-cols-3">
            <div className="md:col-span-1">
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Priority Override
              </label>
              <select
                value={priority}
                onChange={(e) => setPriority(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500"
              >
                <option value="auto">Auto-detect from instruction</option>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
            <div className="md:col-span-1">
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Deadline (Optional)
              </label>
              <input
                type="text"
                value={deadline}
                onChange={(e) => setDeadline(e.target.value)}
                placeholder="e.g., Friday, Q4 2026"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900 outline-none focus:border-indigo-500"
              />
            </div>
            <div className="md:col-span-1">
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
                Constraints (One per line)
              </label>
              <textarea
                rows={2}
                value={constraintsText}
                onChange={(e) => setConstraintsText(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 outline-none focus:border-indigo-500"
              />
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <button
              type="submit"
              disabled={loading || !instruction.trim()}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-50"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Generating Plan…" : "Generate Execution Plan"}
            </button>

            {activePlan && (
              <>
                <button
                  type="button"
                  onClick={() => onNavigate("workflow")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Open Workflow Graph <ArrowRight className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate("approval")}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Edit & Approve Plan <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </>
            )}
          </div>
        </form>
      </div>

      {activePlan ? (
        <div className="space-y-6">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-slate-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-slate-700">
                    {activePlan.plan_id}
                  </span>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                    {activePlan.status}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                    Planner: {activePlan.planner_mode}
                  </span>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      activePlan.dag_valid ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                    }`}
                  >
                    {activePlan.dag_valid ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5" /> DAG Valid
                      </>
                    ) : (
                      <>
                        <AlertTriangle className="h-3.5 w-3.5" /> DAG Invalid
                      </>
                    )}
                  </span>
                </div>
                <h2 className="mt-3 text-lg font-bold text-slate-900">{activePlan.goal}</h2>
                <p className="mt-1 text-sm text-slate-600">{activePlan.summary}</p>
              </div>
            </div>

            <div className="mt-5 grid gap-4 border-t border-slate-100 pt-5 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <div className="text-xs font-medium text-slate-500">Domain & Priority</div>
                <div className="mt-1 text-sm font-semibold text-slate-900">
                  {activePlan.domain.replace(/_/g, " ")} · {activePlan.priority.toUpperCase()}
                </div>
              </div>
              <div>
                <div className="text-xs font-medium text-slate-500">Total Tasks</div>
                <div className="mt-1 text-sm font-semibold text-slate-900">{activePlan.tasks.length} Subtasks</div>
              </div>
              <div>
                <div className="text-xs font-medium text-slate-500">Execution Order</div>
                <div className="mt-1 font-mono text-xs font-semibold text-slate-800">
                  {activePlan.execution_order.join(" → ") || "Unavailable"}
                </div>
              </div>
              <div>
                <div className="text-xs font-medium text-slate-500">Parallel Stages</div>
                <div className="mt-1 flex flex-wrap gap-1.5">
                  {activePlan.parallel_groups.map((grp, i) => (
                    <span
                      key={i}
                      className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700"
                    >
                      <Layers className="h-3 w-3 text-indigo-500" />
                      {grp.join(", ")}
                    </span>
                  ))}
                </div>
              </div>
            </div>

            {activePlan.missing_information.length > 0 && (
              <div className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
                <div className="font-semibold">Missing Information Detected:</div>
                <ul className="mt-1 list-disc pl-4">
                  {activePlan.missing_information.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {activePlan.tasks.map((task) => (
              <div key={task.task_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2">
                    <span className="rounded-md bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-white">
                      {task.task_id}
                    </span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                      {task.priority}
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        task.status === "unassigned"
                          ? "bg-rose-50 text-rose-700"
                          : task.status === "blocked"
                            ? "bg-amber-50 text-amber-700"
                            : "bg-emerald-50 text-emerald-700"
                      }`}
                    >
                      {task.status}
                    </span>
                  </div>
                  <span className="text-xs font-medium text-indigo-700">
                    {task.assigned_agent_name || "Unassigned (Human Intervention)"}
                  </span>
                </div>

                <h3 className="mt-3 text-sm font-semibold text-slate-900">{task.description}</h3>
                <p className="mt-1 text-xs text-slate-600">{task.objective}</p>

                <div className="mt-3 space-y-1.5 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <div>
                    <span className="font-semibold text-slate-700">Capabilities:</span>{" "}
                    {task.required_capabilities.join(", ") || "None"}
                  </div>
                  <div>
                    <span className="font-semibold text-slate-700">Depends on:</span>{" "}
                    {task.depends_on.length > 0 ? task.depends_on.join(", ") : "None (Root / Parallel Ready)"}
                  </div>
                  <div>
                    <span className="font-semibold text-slate-700">Expected Output:</span> {task.expected_output}
                  </div>
                  <div className="text-slate-500">
                    <span className="font-semibold text-slate-600">Selection Note:</span> {task.assignment_explanation}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          Generate a plan above or open one from Planning History to view the decomposed tasks and execution details.
        </div>
      )}
    </div>
  );
}
