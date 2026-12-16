def test_empty_instruction_rejected(client):
    resp = client.post("/api/chief-of-staff/plan", json={"instruction": "   "})
    assert resp.status_code == 422


def test_full_plan_lifecycle_persistence_edit_approve_and_reject(client):
    # 1. Health & agents
    health = client.get("/api/chief-of-staff/health")
    assert health.status_code == 200
    assert health.json()["agent_count"] == 8

    agents_resp = client.get("/api/chief-of-staff/agents")
    assert agents_resp.status_code == 200
    assert len(agents_resp.json()) == 8

    # 2. Plan creation
    create_resp = client.post(
        "/api/chief-of-staff/plan",
        json={
            "instruction": "Research the overseas education market, identify five competitors, analyze their marketing strategies, and prepare a detailed report.",
            "constraints": ["Use public sources only"],
            "use_llm": False,
        },
    )
    assert create_resp.status_code == 201
    plan = create_resp.json()
    plan_id = plan["plan_id"]
    assert plan["status"] == "plan_created"
    assert plan["dag_valid"] is True
    assert len(plan["tasks"]) == 4

    # 3. Persistence & listing
    list_resp = client.get("/api/chief-of-staff/plans")
    assert list_resp.status_code == 200
    assert any(p["plan_id"] == plan_id for p in list_resp.json())

    get_resp = client.get(f"/api/chief-of-staff/plans/{plan_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["goal"] == plan["goal"]

    # 4. Plan editing (modify description & priority)
    edited_tasks = plan["tasks"]
    edited_tasks[0]["description"] = "Collect overseas education market sizing and student mobility trends."
    edited_tasks[0]["priority"] = "urgent"
    edit_resp = client.put(
        f"/api/chief-of-staff/plans/{plan_id}",
        json={"tasks": edited_tasks, "priority": "high"},
    )
    assert edit_resp.status_code == 200
    edited = edit_resp.json()
    assert edited["status"] == "edited"
    assert edited["tasks"][0]["priority"] == "urgent"

    # 5. Editing with circular dependency marks plan invalid and blocks approval
    bad_tasks = edited["tasks"]
    bad_tasks[0]["depends_on"] = [bad_tasks[-1]["task_id"]]
    bad_edit = client.put(f"/api/chief-of-staff/plans/{plan_id}", json={"tasks": bad_tasks})
    assert bad_edit.status_code == 200
    assert bad_edit.json()["dag_valid"] is False
    assert bad_edit.json()["status"] == "invalid"

    blocked_approve = client.post(f"/api/chief-of-staff/plans/{plan_id}/approve", json={"reviewer": "QA"})
    assert blocked_approve.status_code == 422

    # 6. Restore valid DAG and approve
    bad_tasks[0]["depends_on"] = []
    fixed = client.put(f"/api/chief-of-staff/plans/{plan_id}", json={"tasks": bad_tasks})
    assert fixed.json()["dag_valid"] is True

    approve_resp = client.post(
        f"/api/chief-of-staff/plans/{plan_id}/approve",
        json={"reviewer": "Lead Reviewer", "comment": "Approved for next module."},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "approved"
    assert len(approved["approval_records"]) == 1

    # 7. Reject workflow on a second plan
    second_plan = client.post(
        "/api/chief-of-staff/plan",
        json={"instruction": "Analyze sales spreadsheet and prepare a summary report.", "use_llm": False},
    ).json()
    reject_resp = client.post(
        f"/api/chief-of-staff/plans/{second_plan['plan_id']}/reject",
        json={"reviewer": "Lead Reviewer", "reason": "Missing quarterly breakdown."},
    )
    assert reject_resp.status_code == 200
    assert reject_resp.json()["status"] == "rejected"
    assert reject_resp.json()["approval_records"][0]["decision"] == "rejected"


def test_task_add_delete_regenerate_and_agent_registry_api(client, test_db_session):
    _db, TestingSessionLocal = test_db_session
    created = client.post(
        "/api/chief-of-staff/plan",
        json={"instruction": "Research the EV market and prepare a report.", "use_llm": False},
    ).json()
    plan_id = created["plan_id"]

    # Add a custom task and delete nothing, verify persistence in a fresh DB session
    tasks = created["tasks"]
    tasks.append(
        {
            "task_id": "T_EXTRA",
            "description": "Verify financial assumptions for EV distribution.",
            "objective": "Check cost structure",
            "task_type": "financial_analysis",
            "assigned_agent": "financial_analyst",
            "required_capabilities": ["financial_analysis"],
            "required_inputs": ["Market findings"],
            "expected_output": "Cost check summary",
            "depends_on": [tasks[0]["task_id"]],
            "priority": "high",
            "complexity": "medium",
            "validation_criteria": ["Includes unit costs"],
        }
    )
    edited = client.put(f"/api/chief-of-staff/plans/{plan_id}", json={"tasks": tasks}).json()
    assert any(t["task_id"] == "T_EXTRA" for t in edited["tasks"])

    # Verify persistence across a fresh SQLAlchemy session
    from app.database import crud

    with TestingSessionLocal() as fresh_session:
        persisted = crud.get_plan_by_id(fresh_session, plan_id)
        assert persisted is not None
        assert any(t.task_id == "T_EXTRA" for t in persisted.tasks)

    # Delete added task and regenerate
    trimmed = [t for t in edited["tasks"] if t["task_id"] != "T_EXTRA"]
    after_delete = client.put(f"/api/chief-of-staff/plans/{plan_id}", json={"tasks": trimmed}).json()
    assert all(t["task_id"] != "T_EXTRA" for t in after_delete["tasks"])

    regenerated = client.put(f"/api/chief-of-staff/plans/{plan_id}", json={"regenerate": True}).json()
    assert regenerated["plan_id"] == plan_id
    assert regenerated["status"] == "plan_created"

    # Register a new dynamic agent and toggle its availability
    reg_resp = client.post(
        "/api/chief-of-staff/agents",
        json={
            "agent_name": "Legal Reviewer",
            "description": "Handles contract and compliance planning.",
            "capabilities": ["legal_compliance_audit", "patent_filing"],
            "supported_task_types": ["legal_audit"],
        },
    )
    assert reg_resp.status_code == 201
    agent_id = reg_resp.json()["agent_id"]

    patch_resp = client.patch(
        f"/api/chief-of-staff/agents/{agent_id}",
        json={"availability": "inactive"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["availability"] == "inactive"

