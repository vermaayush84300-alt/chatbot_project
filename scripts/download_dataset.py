"""Inspect, download, validate, and normalize Microsoft TaskBench from Hugging Face.

Usage (from project root with backend venv activated):
    python scripts/download_dataset.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
from datasets import load_dataset
from huggingface_hub import HfApi, hf_hub_download

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.services.dataset_service import DatasetService  # noqa: E402

HF_SPLITS_URL = "https://datasets-server.huggingface.co/splits?dataset=microsoft%2FTaskbench"


def inspect_and_download(dataset_id: str, configs_filter: list[str] | None = None, sample_size: int = 3) -> int:
    raw_dir = PROJECT_ROOT / "data" / "raw" / "taskbench"
    raw_dir.mkdir(parents=True, exist_ok=True)

    print(f"[1/5] Querying Hugging Face datasets-server splits API for '{dataset_id}'...")
    splits_payload = None
    try:
        resp = httpx.get(HF_SPLITS_URL, timeout=30)
        resp.raise_for_status()
        splits_payload = resp.json()
        print("      Splits API returned:", json.dumps(splits_payload.get("splits", []), indent=2))
    except Exception as exc:
        print(f"ERROR: Network or API failure querying datasets-server: {exc}")
        return 1

    print(f"[2/5] Inspecting dataset card and license via HfApi for '{dataset_id}'...")
    try:
        api = HfApi()
        info = api.dataset_info(dataset_id)
        card_dict = info.card_data.to_dict() if info.card_data else {}
        readme_local = hf_hub_download(repo_id=dataset_id, filename="README.md", repo_type="dataset")
        readme_text = Path(readme_local).read_text(encoding="utf-8")
        (raw_dir / "README_taskbench.md").write_text(readme_text, encoding="utf-8")
    except Exception as exc:
        print(f"ERROR: Could not fetch dataset metadata/license (access or network error): {exc}")
        return 1

    available_splits = splits_payload.get("splits", [])
    if not available_splits:
        print("ERROR: No configurations or splits were reported by Hugging Face.")
        return 1

    metadata = {
        "dataset_id": dataset_id,
        "inspected_at": datetime.now(timezone.utc).isoformat(),
        "license": card_dict.get("license"),
        "language": card_dict.get("language"),
        "tags": info.tags,
        "available_splits": available_splits,
        "configs_downloaded": [],
    }

    print("[3/5] Downloading and saving raw subsets to data/raw/taskbench/...")
    downloaded_files: list[Path] = []
    for item in available_splits:
        cfg = item["config"]
        split = item["split"]
        if configs_filter and cfg not in configs_filter:
            continue
        try:
            ds = load_dataset(dataset_id, cfg, split=split)
        except Exception as exc:
            print(f"ERROR: Failed to download config={cfg}, split={split}: {exc}")
            return 1

        print(f"      Config={cfg} | Split={split} | Rows={len(ds)} | Columns={ds.column_names}")
        for idx in range(min(sample_size, len(ds))):
            sample = ds[idx]
            print(f"        Sample[{idx}]: id={sample.get('id')} type={sample.get('type')} n_tools={sample.get('n_tools')} instr={str(sample.get('instruction'))[:90]}...")

        out_parquet = raw_dir / f"{cfg}_raw.parquet"
        ds.to_parquet(str(out_parquet))
        downloaded_files.append(out_parquet)

        # Download tool_desc.json if present for this config
        tool_desc_remote = f"data_{cfg}/tool_desc.json"
        try:
            tool_desc_local = hf_hub_download(repo_id=dataset_id, filename=tool_desc_remote, repo_type="dataset")
            (raw_dir / f"{cfg}_tool_desc.json").write_text(
                Path(tool_desc_local).read_text(encoding="utf-8"), encoding="utf-8"
            )
        except Exception:
            pass

        metadata["configs_downloaded"].append(
            {
                "config": cfg,
                "split": split,
                "row_count": len(ds),
                "columns": ds.column_names,
                "raw_file": str(out_parquet),
            }
        )

    (raw_dir / "taskbench_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("[4/5] Validating and normalizing records via DatasetService -> data/processed/...")
    service = DatasetService(PROJECT_ROOT / "data")
    summary = service.process_taskbench_raw(downloaded_files)

    print("[5/5] TaskBench ingestion complete:")
    print(json.dumps(summary, indent=2))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and download Microsoft TaskBench safely.")
    parser.add_argument("--dataset", default="microsoft/Taskbench")
    parser.add_argument("--configs", nargs="*", default=None, help="Optional subset of configs to download.")
    parser.add_argument("--sample-size", type=int, default=2)
    args = parser.parse_args()
    raise SystemExit(inspect_and_download(args.dataset, args.configs, args.sample_size))


if __name__ == "__main__":
    main()
