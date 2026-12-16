import time


def test_module5_scenarios_a_through_f(client):
    # Scenario A: Agent Performance Evaluation after real Module 2 execution
    plan = client.post(
        "/api/chief-of-staff/plan",
        json={"instruction": "Research the EV market in India and prepare a report.", "use_llm": False},
    ).json()
    client.post(f"/api/chief-of-staff/plans/{plan['plan_id']}/approve", json={"reviewer": "QA"})
    exec_id = client.post(
        f"/api/executions/from-plan/{plan['plan_id']}",
        json={"config": {"use_llm": False}},
    ).json()["execution_id"]
    client.post(f"/api/executions/{exec_id}/start")
    for _ in range(40):
        if client.get(f"/api/executions/{exec_id}").json()["status"] == "COMPLETED":
            break
        time.sleep(0.1)

    ev = client.get("/api/v1/evaluation/agents/market_researcher").json()
    assert ev["assigned_tasks"] >= 1
    assert ev["completed_tasks"] >= 1
    assert ev["completion_rate"] > 0

    # Feedback deduplication
    fb1 = client.post(
        "/api/v1/feedback",
        json={"execution_id": exec_id, "agent_id": "market_researcher", "rating": 5, "comment": "Accurate market scoping"},
    ).json()
    assert fb1["duplicate"] is False
    fb2 = client.post(
        "/api/v1/feedback",
        json={"execution_id": exec_id, "agent_id": "market_researcher", "rating": 5, "comment": "Accurate market scoping"},
    ).json()
    assert fb2["duplicate"] is True

    # Scenario B & C: Benchmark & Controlled Experiment
    bm = client.post(
        "/api/v1/benchmarks",
        json={
            "name": "EV Market Benchmark",
            "category": "research_and_retrieval",
            "instruction": "Research the EV market in India and compare 3 competitors.",
            "expected_agents": ["market_researcher", "competitor_analyst"],
        },
    ).json()
    brun = client.post(f"/api/v1/benchmarks/{bm['benchmark_id']}/run").json()
    assert brun["passed"] is True
    assert brun["dag_valid"] is True

    exp = client.post(
        "/api/v1/experiments",
        json={
            "hypothesis": "Adding competitor_analyst improves coverage",
            "objective": "Verify DAG and agent match",
            "benchmark_id": bm["benchmark_id"],
        },
    ).json()
    exp_run = client.post(f"/api/v1/experiments/{exp['experiment_id']}/run").json()
    assert exp_run["status"] == "COMPLETED"
    assert exp_run["results"]["candidate"]["benchmark_passed"] is True

    # Scenario D: Failure Analysis
    fa = client.post("/api/v1/failures/analyze").json()
    assert "analyzed_count" in fa

    # Scenario E & F: Controlled Improvement, Approval, Deployment & Rollback
    rec = client.post(
        "/api/v1/optimization/recommend",
        json={
            "target_component": "market_researcher.prompt",
            "current_config": {"version": "v1"},
            "proposed_config": {"version": "v2"},
            "problem": "Missing regional breakdown",
            "expected_benefit": "Higher completeness",
        },
    ).json()
    assert rec["status"] == "APPROVAL_PENDING"

    # Unapproved recommendation cannot be deployed
    blocked_dep = client.post(f"/api/v1/improvements/{rec['recommendation_id']}/deploy")
    assert blocked_dep.status_code == 409

    client.post(f"/api/v1/improvements/{rec['recommendation_id']}/approve", json={"reviewer": "Lead"})
    dep = client.post(f"/api/v1/improvements/{rec['recommendation_id']}/deploy").json()
    assert dep["status"] == "ACTIVE"

    rb = client.post(f"/api/v1/deployments/{dep['deployment_id']}/rollback?reason=Latency+spike").json()
    assert rb["restored_config"] == {"version": "v1"}
