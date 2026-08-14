#!/usr/bin/env python3
"""Result scoring adapter — load config from config.yaml, call per-app scoring.py."""
import json
import os
import sys
import importlib.util
from pathlib import Path
from typing import Optional

import yaml

CONFIG_DIR = Path(__file__).parent
DEFAULT_CONFIG = CONFIG_DIR / "config.yaml"


def load_config(path: Path | None = None) -> dict:
    p = path or DEFAULT_CONFIG
    if not p.exists():
        raise FileNotFoundError(f"Config not found: {p}")
    return yaml.safe_load(p.read_text())


def build_registry(cfg: dict) -> dict:
    """Build PROJECT_REGISTRY from config.yaml apps section."""
    registry = {}
    for key, app in cfg.get("apps", {}).items():
        entry = {
            "display": app["display"],
            "variants": app.get("variants", []),
            "score_source": app.get("result_scoring", {}).get("source", "none"),
            "score_key": app.get("result_scoring", {}).get("score_key", "total_score"),
            "input_file": app.get("result_scoring", {}).get("input_file", ""),
            "scoring_module": app.get("result_scoring", {}).get("scoring_module", "scoring"),
            "scoring_func": app.get("result_scoring", {}).get("scoring_func", "calculate_score"),
            "needs_ground_truth": app.get("result_scoring", {}).get("needs_ground_truth", False),
        }
        registry[key] = entry
    return registry


def get_results_root(cfg: dict) -> Path:
    env = os.environ.get("RESULTS_ROOT", "")
    if env:
        return Path(env)
    return Path(cfg.get("results", {}).get("root", "~/RESULTS")).expanduser()


def get_project_config(app_name: str, registry: dict) -> Optional[dict]:
    for key, cfg in registry.items():
        if key in app_name.lower() or app_name in cfg.get("variants", []):
            return cfg
    return None


def load_scoring_module(project_dir: Path, module_name: str = "scoring"):
    scoring_py = project_dir / f"{module_name}.py"
    if not scoring_py.exists():
        scoring_py = project_dir.parent / f"{module_name}.py"
    if not scoring_py.exists():
        return None
    spec = importlib.util.spec_from_file_location(module_name, str(scoring_py))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def get_result_score(session_dir: Path, proj_cfg: dict,
                     project_dir: Optional[Path] = None) -> Optional[float]:
    source = proj_cfg.get("score_source", "none")
    if source in ("none", "llm_judge"):
        return None

    if source == "execution_log":
        elog = session_dir / "execution_log.json"
        if not elog.exists():
            return None
        try:
            data = json.loads(elog.read_text())
            score = data.get("score", {})
            if isinstance(score, dict):
                return score.get("total_score")
            return score if isinstance(score, (int, float)) else None
        except Exception:
            return None

    if source == "post_hoc":
        input_file = proj_cfg.get("input_file", "")
        input_path = session_dir / input_file
        if not input_path.exists():
            return None
        if project_dir is None:
            return None

        mod = load_scoring_module(project_dir, proj_cfg.get("scoring_module", "scoring"))
        if mod is None:
            return None
        func = getattr(mod, proj_cfg.get("scoring_func", ""), None)
        if func is None:
            return None

        try:
            vdata = json.loads(input_path.read_text())

            if proj_cfg.get("needs_ground_truth"):
                gt_dir = project_dir / "ground_truth"
                if gt_dir.exists():
                    import re
                    m = re.match(r"\d+_\d+_(\d+)_", session_dir.name)
                    if m:
                        gt_files = list(gt_dir.glob(f"{m.group(1)}_*.json"))
                        if gt_files:
                            gt = json.loads(gt_files[0].read_text())
                            result = func(vdata, gt)
                        else:
                            return None
                    else:
                        return None
                else:
                    return None
            else:
                result = func(vdata)

            return result.get(proj_cfg.get("score_key", "total_score"))
        except Exception:
            return None

    return None


def get_project_dir(results_root: Path, model: str, variant: str) -> Optional[Path]:
    proj_dir = results_root / model / variant
    return proj_dir if proj_dir.exists() else None
