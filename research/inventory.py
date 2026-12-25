"""Read data only. Never execute trajectory content or publish arguments."""
import json
from pathlib import Path
from collections import Counter
import pyarrow.parquet as pq

counts = Counter()
domains = Counter()
tools = Counter()
errors = Counter()
for p in sorted(Path("data/exgentic").rglob("*.parquet")):
    for batch in pq.ParquetFile(p).iter_batches(batch_size=8):
        for row in batch.to_pylist():
            counts["exgentic_runs"] += 1
            domains[str(row.get("benchmark"))] += 1
            counts["exgentic_success"] += row.get("success") is True
            for span in row.get("spans") or []:
                a = span.get("attributes") or {}
                if a.get("gen_ai.usage.input_tokens") is not None:
                    counts["exgentic_usage_events"] += 1
                    counts["exgentic_input_tokens"] += a["gen_ai.usage.input_tokens"]
                    counts["exgentic_output_tokens"] += a.get("gen_ai.usage.output_tokens") or 0
                if a.get("error.type"):
                    counts["exgentic_error_spans"] += 1
for p in sorted(Path("data/wildclaw/traces").rglob("*.jsonl")):
    counts["wildclaw_runs"] += 1
    pending = set()
    for line in p.open():
        event = json.loads(line)
        m = event.get("message") or {}
        if m.get("role") == "toolResult":
            counts["wildclaw_results"] += 1
            pending.discard(m.get("toolCallId"))
            counts["wildclaw_error_results"] += bool(m.get("isError"))
        for part in m.get("content") or []:
            if isinstance(part, dict) and part.get("type") == "toolCall":
                counts["wildclaw_calls"] += 1
                pending.add(part.get("id"))
                # Only publish fixed allowlisted tool names.
                name = part.get("name")
                tools[name if name in {"exec","process","read","write","edit","web_fetch","web_search","image","memory_search"} else "other"] += 1
    counts["wildclaw_unmatched_ids"] += len(pending)
assert counts["exgentic_runs"] == 10056, counts
assert counts["wildclaw_runs"] == 720, counts
Path("reports").mkdir(exist_ok=True)
Path("reports/inventory.json").write_text(json.dumps({"counts":dict(counts),"benchmarks":dict(domains),"wildclaw_tools":dict(tools),"limitations":"Raw event inventory; no causal intervention or live savings established."}, indent=2))
print(json.dumps(dict(counts), indent=2))
