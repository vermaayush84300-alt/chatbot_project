import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import path from "node:path";

test("frontend API client targets Chief of Staff backend routes", () => {
  const apiSource = fs.readFileSync(path.resolve("services/api.ts"), "utf8");
  assert.match(apiSource, /\/api\/chief-of-staff\/health/);
  assert.match(apiSource, /\/api\/chief-of-staff\/plan/);
  assert.match(apiSource, /\/api\/chief-of-staff\/plans/);
  assert.match(apiSource, /\/api\/chief-of-staff\/agents/);
  assert.match(apiSource, /\/approve/);
  assert.match(apiSource, /\/reject/);
  assert.match(apiSource, /\/api\/v1\/chat\/agents/);
});

test("workflow graph builds nodes and edges from parallel_groups and depends_on", () => {
  const wfSource = fs.readFileSync(path.resolve("components/WorkflowGraph.tsx"), "utf8");
  assert.match(wfSource, /parallel_groups/);
  assert.match(wfSource, /depends_on/);
  assert.match(wfSource, /ReactFlow/);
});

test("workflow DAG exposes per-task selection details", () => {
  const graphSource = fs.readFileSync(path.resolve("components/WorkflowGraph.tsx"), "utf8");
  assert.match(graphSource, /onNodeClick/);
  assert.match(graphSource, /Selected task/);
  assert.match(graphSource, /selectedTask\.expected_output/);
});
