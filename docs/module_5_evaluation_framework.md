# Module 5 Evaluation Framework

- **Measure First:** Individual metrics (completion rate, failure rate, avg duration, tool-call count, retry count, schema validity) are always reported separately with explicit weighting if any composite summary is shown.
- **Deterministic First:** Schema, calculation, and regression checks run deterministically; model-assisted scoring is never the sole source of truth.
- **No Unverified Claims:** Benchmark results are clearly separated from production execution metrics.
