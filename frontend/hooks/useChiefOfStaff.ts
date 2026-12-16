"use client";

import { useCallback, useEffect, useState } from "react";
import { chiefOfStaffApi } from "@/services/api";
import type {
  AgentAvailability,
  AgentDefinition,
  DatasetSummary,
  ExecutionPlan,
  HealthStatus,
  PlanSummary,
  Priority,
  TaskNode,
} from "@/types/planning";

export function useChiefOfStaff() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [datasets, setDatasets] = useState<DatasetSummary | null>(null);
  const [agents, setAgents] = useState<AgentDefinition[]>([]);
  const [plans, setPlans] = useState<PlanSummary[]>([]);
  const [activePlan, setActivePlan] = useState<ExecutionPlan | null>(null);
  const [loading, setLoading] = useState(false);
  const [initializing, setInitializing] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, a, p, d] = await Promise.all([
        chiefOfStaffApi.getHealth(),
        chiefOfStaffApi.getAgents(),
        chiefOfStaffApi.getPlans(),
        chiefOfStaffApi.getDatasetSummary(),
      ]);
      setHealth(h);
      setAgents(a);
      setPlans(p);
      setDatasets(d);
      if (p.length > 0) {
        setActivePlan((prev) => {
          if (!prev) {
            chiefOfStaffApi.getPlan(p[0].plan_id).then(setActivePlan).catch(() => {});
          }
          return prev;
        });
      }
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect to OpenCrewBot backend.");
    } finally {
      setInitializing(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const generatePlan = useCallback(
    async (payload: {
      instruction: string;
      constraints: string[];
      priority?: Priority;
      deadline?: string;
    }) => {
      setLoading(true);
      setError(null);
      setNotice(null);
      try {
        const created = await chiefOfStaffApi.createPlan({ ...payload, use_llm: true });
        setActivePlan(created);
        setNotice(`Plan ${created.plan_id} created (${created.tasks.length} tasks). Review and approve before downstream execution.`);
        await refreshAll();
        return created;
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Failed to generate execution plan.";
        setError(msg);
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refreshAll],
  );

  const selectPlan = useCallback(async (planId: string) => {
    setLoading(true);
    setError(null);
    try {
      const plan = await chiefOfStaffApi.getPlan(planId);
      setActivePlan(plan);
      return plan;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load plan.");
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const savePlanEdits = useCallback(
    async (
      planId: string,
      payload: { goal?: string; priority?: Priority; constraints?: string[]; tasks?: TaskNode[] },
    ) => {
      setLoading(true);
      setError(null);
      setNotice(null);
      try {
        const updated = await chiefOfStaffApi.updatePlan(planId, payload);
        setActivePlan(updated);
        setNotice(
          updated.dag_valid
            ? "Plan updated and DAG re-validated successfully."
            : "Plan saved with validation errors — resolve DAG issues before approval.",
        );
        await refreshAll();
        return updated;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to update plan.");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refreshAll],
  );

  const regeneratePlan = useCallback(
    async (planId: string) => {
      setLoading(true);
      setError(null);
      setNotice(null);
      try {
        const updated = await chiefOfStaffApi.updatePlan(planId, { regenerate: true });
        setActivePlan(updated);
        setNotice(`Plan ${planId} regenerated from original instruction.`);
        await refreshAll();
        return updated;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to regenerate plan.");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refreshAll],
  );

  const approvePlan = useCallback(
    async (planId: string, reviewer: string, comment: string) => {
      setLoading(true);
      setError(null);
      setNotice(null);
      try {
        const updated = await chiefOfStaffApi.approvePlan(planId, reviewer, comment);
        setActivePlan(updated);
        setNotice("Plan approved and recorded in SQLite. Ready for downstream Module 2+ execution (not executed here).");
        await refreshAll();
        return updated;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to approve plan.");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refreshAll],
  );

  const rejectPlan = useCallback(
    async (planId: string, reviewer: string, reason: string) => {
      setLoading(true);
      setError(null);
      setNotice(null);
      try {
        const updated = await chiefOfStaffApi.rejectPlan(planId, reviewer, reason);
        setActivePlan(updated);
        setNotice("Plan rejected and recorded in approval history.");
        await refreshAll();
        return updated;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to reject plan.");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [refreshAll],
  );

  const toggleAgentAvailability = useCallback(
    async (agentId: string, nextStatus: AgentAvailability) => {
      setError(null);
      try {
        await chiefOfStaffApi.updateAgentAvailability(agentId, nextStatus);
        await refreshAll();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to update agent availability.");
      }
    },
    [refreshAll],
  );

  const registerNewAgent = useCallback(
    async (payload: {
      agent_name: string;
      description: string;
      capabilities: string[];
      supported_task_types: string[];
      expected_output: string;
    }) => {
      setError(null);
      try {
        const created = await chiefOfStaffApi.registerAgent(payload);
        setNotice(`Agent '${created.agent_name}' registered in SQLite.`);
        await refreshAll();
        return created;
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to register agent.");
        return null;
      }
    },
    [refreshAll],
  );

  return {
    health,
    datasets,
    agents,
    plans,
    activePlan,
    loading,
    initializing,
    error,
    notice,
    setError,
    setNotice,
    refreshAll,
    generatePlan,
    selectPlan,
    savePlanEdits,
    regeneratePlan,
    approvePlan,
    rejectPlan,
    toggleAgentAvailability,
    registerNewAgent,
  };
}
