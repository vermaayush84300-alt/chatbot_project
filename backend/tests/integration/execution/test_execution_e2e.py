import time


def test_end_to_end_module1_to_module2_execution(client):
    # 1. Create & approve Module 1 plan
    plan = client.post(
        "/api/chief-of-staff/plan",
        json={
            "instruction": "Research the online education market, compare 3 competitors, analyze estimated startup costs, and prepare a business report.",
            "use_llm": False,
        },
    ).json()
    plan_id = plan["plan_id"]
    client.post(f"/api/chief-of-staff/plans/{plan_id}/approve", json={"reviewer": "QA"})

    # 2. Initialize Module 2 execution
    exec_resp = client.post(
        f"/api/executions/from-plan/{plan_id}",
        json={"config": {"max_concurrency": 3, "use_llm": False}},
    )
    assert exec_resp.status_code == 201
    execution_id = exec_resp.json()["execution_id"]
    assert exec_resp.json()["status"] == "READY"

    # 3. Start execution
    start_resp = client.post(f"/api/executions/{execution_id}/start")
    assert start_resp.status_code == 200

    # 4. Poll briefly for async background execution to complete
    final_status = None
    for _ in range(40):
        cur = client.get(f"/api/executions/{execution_id}").json()
        final_status = cur["status"]
        if final_status in {"COMPLETED", "PARTIALLY_COMPLETED", "FAILED"}:
            break
        time.sleep(0.1)

    assert final_status == "COMPLETED"

    # 5. Verify tasks, tool calls, messages, events, artifacts, and report
    tasks = client.get(f"/api/executions/{execution_id}/tasks").json()
    assert all(t["state"] == "COMPLETED" for t in tasks)

    tool_calls = client.get(f"/api/executions/{execution_id}/tool-calls").json()
    assert len(tool_calls) >= 2

    messages = client.get(f"/api/executions/{execution_id}/messages").json()
    assert len(messages) >= 2

    events = client.get(f"/api/executions/{execution_id}/events").json()
    assert any(e["event_type"] == "execution.completed" for e in events)

    artifacts = client.get(f"/api/executions/{execution_id}/artifacts").json()
    assert len(artifacts) >= 1

    dl = client.get(f"/api/artifacts/{artifacts[0]['artifact_id']}/download")
    assert dl.status_code == 200

    report = client.get(f"/api/executions/{execution_id}/report").json()
    assert report["final_status"] == "COMPLETED"
    assert len(report["completed_tasks"]) == len(tasks)
