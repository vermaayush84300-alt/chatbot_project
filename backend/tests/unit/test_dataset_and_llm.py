import json
from pathlib import Path
import pandas as pd
import pytest

from app.config import Settings
from app.core.instruction_parser import InstructionParser
from app.schemas.planning import ParsedInstruction
from app.services.dataset_service import DatasetService
from app.services.llm_service import LLMService, LLMUnavailableError


def test_invalid_json_from_llm_raises_unavailable_error():
    with pytest.raises(LLMUnavailableError):
        LLMService._extract_json_object("{not valid json")


def test_llm_provider_failure_triggers_deterministic_fallback(monkeypatch):
    settings = Settings(llm_provider="openai", llm_api_key="sk-invalid-test-key", llm_timeout_seconds=1)
    llm = LLMService(settings)

    def failing_call(*args, **kwargs):
        raise LLMUnavailableError("Simulated provider outage")

    monkeypatch.setattr(llm, "generate_structured_json", failing_call)
    parser = InstructionParser(llm=llm)
    parsed = parser.parse("Research the EV market and prepare a report.", use_llm=True)

    assert isinstance(parsed, ParsedInstruction)
    assert parsed.source == "deterministic_fallback"
    assert "market_research" in parsed.required_capabilities


def test_dataset_loading_and_validation_handles_bad_records(tmp_path: Path):
    raw_dir = tmp_path / "raw" / "taskbench"
    raw_dir.mkdir(parents=True)

    df = pd.DataFrame(
        [
            {
                "id": "100",
                "n_tools": 2,
                "type": "chain",
                "instruction": "Step one then step two",
                "tool_steps": json.dumps(["Step 1", "Step 2"]),
                "tool_nodes": json.dumps([{"task": "tool_a"}, {"task": "tool_b"}]),
                "tool_links": json.dumps([{"source": "tool_a", "target": "tool_b"}]),
            },
            {
                "id": "100",  # duplicate
                "n_tools": 2,
                "type": "chain",
                "instruction": "Step one then step two",
                "tool_steps": json.dumps(["Step 1", "Step 2"]),
                "tool_nodes": json.dumps([{"task": "tool_a"}, {"task": "tool_b"}]),
                "tool_links": json.dumps([]),
            },
            {
                "id": "101",
                "n_tools": 1,
                "type": "single",
                "instruction": "",  # missing instruction
                "tool_steps": "[]",
                "tool_nodes": json.dumps([{"task": "tool_a"}]),
                "tool_links": "[]",
            },
            {
                "id": "102",
                "n_tools": 1,
                "type": "single",
                "instruction": "Broken JSON row",
                "tool_steps": "[]",
                "tool_nodes": "{broken json",  # invalid JSON
                "tool_links": "[]",
            },
        ]
    )
    raw_file = raw_dir / "sample_raw.parquet"
    df.to_parquet(raw_file, index=False)

    service = DatasetService(data_dir=tmp_path)
    summary = service.process_taskbench_raw([raw_file])

    assert summary["total_raw_records"] == 4
    assert summary["dropped_missing_values"] == 1
    assert summary["dropped_duplicates"] == 1
    assert summary["dropped_invalid_json_or_empty_nodes"] == 1
    assert summary["total_valid_normalized_records"] == 1
    assert summary["dag_valid_count"] == 1
