from huggingface_hub import snapshot_download
from pathlib import Path

for repo, rev, target in [
    ("Exgentic/agent-llm-traces-v2", "a66623128fe567c67c3cc467642c671a465f8fc2", "exgentic"),
    ("internlm/WildClawBench-Trajectories", "f2cafb4e53d0f5ae8edd2097c3b60276ecf2d04f", "wildclaw"),
]:
    snapshot_download(repo_id=repo, repo_type="dataset", revision=rev,
                      local_dir=str(Path("data") / target),
                      allow_patterns=["*.parquet", "*.jsonl", "README.md"])
