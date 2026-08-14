#!/usr/bin/env python3
"""AINativeBench Scorer — trajectory + result scoring, driven by config.yaml."""
import argparse
import json
import os
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Optional

import yaml

sys.path.insert(0, str(Path(__file__).parent))

from trajectory import (
    extract_nodes, score_trace_light,
    TrajectoryScorer, load_gt_steps, load_focused_tools,
)
from result import (
    get_result_score, get_project_config, get_project_dir,
    load_config, build_registry,
)

CONFIG_DIR = Path(__file__).parent
DEFAULT_CONFIG = CONFIG_DIR / "config.yaml"
TRAJ_CONFIG_DIR = CONFIG_DIR / "configs"


def load_traj_config(proj_key: str) -> Optional[dict]:
    p = TRAJ_CONFIG_DIR / f"{proj_key}.yaml"
    if p.exists():
        return yaml.safe_load(p.read_text())
    return None


def scan_sessions(results_root: Path, model: str, variant: str) -> list[Path]:
    proj_dir = results_root / model / variant / "test_results"
    if not proj_dir.exists():
        return []
    return sorted(d for d in proj_dir.iterdir() if d.is_dir())


def score_all(args, cfg: dict) -> dict:
    """Main scoring loop."""
    models = args.models.split(",") if args.models else cfg.get("results", {}).get("models", ["DeepSeek-V3-1"])
    registry = build_registry(cfg)
    results_root = Path(os.environ.get("RESULTS_ROOT", cfg.get("results", {}).get("root", "~/RESULTS"))).expanduser()
    results = defaultdict(lambda: defaultdict(list))

    traj_cfg = cfg.get("trajectory", {})

    for proj_key, proj_cfg in registry.items():
        display = proj_cfg["display"]
        gt_config = load_traj_config(proj_key)
        # Merge global trajectory config into per-app config
        if gt_config:
            gt_config.setdefault("weights", traj_cfg.get("weights", {}))
        scorer = TrajectoryScorer(gt_config, mode=traj_cfg.get("mode", "v2")) if gt_config else None
        gt_steps = load_gt_steps(gt_config) if gt_config else []
        focused = []  # focused tools from per-app config
        if gt_config:
            focused = [t["name"] for t in gt_config.get("focused_tools", [])]

        for variant in proj_cfg.get("variants", []):
            for model in models:
                sessions = scan_sessions(results_root, model, variant)
                if not sessions:
                    continue

                if args.verbose:
                    print(f"  {display} / {model} / {variant}: {len(sessions)} sessions")

                project_dir = get_project_dir(results_root, model, variant)

                for session_dir in sessions:
                    trace_file = session_dir / "langfuse_trace.json"
                    if not trace_file.exists():
                        continue

                    session_result = {
                        "session": session_dir.name,
                        "model": model,
                        "variant": variant,
                        "app": display,
                    }

                    if scorer and gt_steps:
                        try:
                            nodes = extract_nodes(trace_file)
                            if nodes:
                                traj_result = scorer.score(gt_steps, nodes, focused)
                                session_result["traj_score"] = traj_result.trajectory_score
                                session_result["traj_detail"] = traj_result.to_dict()
                        except Exception as e:
                            if args.verbose:
                                print(f"    traj error {session_dir.name}: {e}")

                    light = score_trace_light(trace_file)
                    session_result.update(light)

                    result_score = get_result_score(session_dir, proj_cfg, project_dir)
                    if result_score is not None:
                        session_result["result_score"] = result_score

                    results[display][model].append(session_result)

        total = sum(len(v) for v in results[display].values())
        if total > 0:
            print(f"  {display}: {total} sessions scored")

    # ── Leaderboard ──
    print(f"\n{'=' * 80}")
    print("LEADERBOARD SUMMARY")
    print(f"{'=' * 80}")

    leaderboard = {}
    for app, model_data in results.items():
        leaderboard[app] = {}
        for model, sessions in model_data.items():
            traj_scores = [s["traj_score"] for s in sessions if "traj_score" in s]
            result_scores = [s["result_score"] for s in sessions if "result_score" in s]
            entry = {"n_sessions": len(sessions), "n_traj": len(traj_scores), "n_result": len(result_scores)}
            if traj_scores:
                entry["traj_mean"] = round(statistics.mean(traj_scores), 1)
                entry["traj_std"] = round(statistics.stdev(traj_scores), 1) if len(traj_scores) > 1 else 0
            if result_scores:
                entry["result_mean"] = round(statistics.mean(result_scores), 1)
                entry["result_std"] = round(statistics.stdev(result_scores), 1) if len(result_scores) > 1 else 0
            tools_list = [s.get("n_tools", 0) for s in sessions]
            entry["avg_tools"] = round(statistics.mean(tools_list), 1) if tools_list else 0
            leaderboard[app][model] = entry

            traj_str = f"T={entry.get('traj_mean', 0):.1f}±{entry.get('traj_std', 0):.0f}" if traj_scores else "T=N/A"
            res_str = f"R={entry.get('result_mean', 0):.1f}±{entry.get('result_std', 0):.0f}" if result_scores else "R=N/A"
            print(f"  {app:<22} {model:<30} n={len(sessions):>4}  {traj_str:<15} {res_str:<15}  tools={entry['avg_tools']:.1f}")

    return {"leaderboard": leaderboard, "sessions": {app: dict(model_data) for app, model_data in results.items()}}


def main() -> None:
    parser = argparse.ArgumentParser(description="AINativeBench Leaderboard Scorer")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="Path to config.yaml")
    parser.add_argument("--models", type=str, default=None, help="Comma-separated model list (overrides config)")
    parser.add_argument("--output", type=str, default=None, help="Output JSON file")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    args = parser.parse_args()

    cfg = load_config(args.config)
    result = score_all(args, cfg)

    if args.output:
        Path(args.output).write_text(json.dumps(result, indent=2, ensure_ascii=False))
        print(f"\nSaved to {args.output}")
    else:
        print("\nUse --output <file> to save full results")


if __name__ == "__main__":
    main()
