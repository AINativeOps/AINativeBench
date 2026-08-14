#!/usr/bin/env python3
"""LLM Judge — evaluate AI agent output quality using GPT-4o.

Usage:
    python3 llm_judge.py --input-dir /path/to/RESULTS --model DeepSeek-V3-1
    python3 llm_judge.py --input-dir /path/to/RESULTS --model DeepSeek-V3-1 --apps recruitment,game_builder
    python3 llm_judge.py --input-dir /path/to/RESULTS --judge-model gpt-4o --samples 30
"""
import argparse
import asyncio
import json
import os
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

from openai import AsyncOpenAI

# ═══════════════════════════════════════════════════════════════
# Extractors per app
# ═══════════════════════════════════════════════════════════════


def extract_email_output(session_dir: Path) -> str | None:
    de = session_dir / "draft_email.json"
    if de.exists():
        try:
            d = json.loads(de.read_text())
            body = d.get("body", "")
            subject = d.get("subject", "")
            recipient = d.get("recipient", "")
            if body:
                return f"Subject: {subject}\nTo: {recipient}\n\n{body[:2000]}"
        except Exception:
            pass
    # Fallback: read GENERATION outputs from trace
    lt = session_dir / "langfuse_trace.json"
    if lt.exists():
        try:
            td = json.loads(lt.read_text())
            for obs in td.get("observations", []):
                out = str(obs.get("output", ""))
                if obs.get("type") == "GENERATION" and len(out) > 200:
                    return out[:2000]
        except Exception:
            pass
    return None


def extract_recruitment_output(session_dir: Path) -> str | None:
    lt = session_dir / "langfuse_trace.json"
    if not lt.exists():
        return None
    try:
        td = json.loads(lt.read_text())
        outputs = []
        for obs in td.get("observations", []):
            out = str(obs.get("output", ""))
            if obs.get("type") == "GENERATION" and len(out) > 300:
                outputs.append(out[:1500])
                if len(outputs) >= 3:
                    break
        return "\n---\n".join(outputs[:3]) if outputs else None
    except Exception:
        return None


def extract_book_output(session_dir: Path) -> str | None:
    chapters_dir = session_dir / "chapters"
    if chapters_dir.exists():
        try:
            texts = []
            for cf in sorted(chapters_dir.glob("*.md"))[:3]:
                txt = cf.read_text()[:2000]
                texts.append(f"### {cf.name}\n{txt}")
            if texts:
                return "\n\n".join(texts)
        except Exception:
            pass
    # Fallback: A2A variant stores chapter in results.json
    rf = session_dir / "results.json"
    if rf.exists():
        try:
            d = json.loads(rf.read_text())
            chapter = d.get("chapter", {})
            content = chapter.get("content", "")
            title = chapter.get("title", "")
            if content:
                return f"Title: {title}\n\n{content[:2000]}"
            outline = d.get("outline", {})
            ch_list = outline.get("chapters", [])
            if ch_list:
                return json.dumps(ch_list, indent=2)[:2000]
        except Exception:
            pass
    return None


def extract_game_output(session_dir: Path) -> str | None:
    gf = session_dir / "generated_game.py"
    if not gf.exists():
        return None
    try:
        code = gf.read_text()[:3000]
        desc_file = session_dir / "game_description.txt"
        desc = desc_file.read_text()[:500] if desc_file.exists() else ""
        return f"Game description: {desc}\n\nCode:\n{code}"
    except Exception:
        return None


def extract_selfeval_output(session_dir: Path) -> str | None:
    xf = session_dir / "x_post.md"
    if xf.exists():
        try:
            text = xf.read_text()[:2000]
            if len(text) > 100:
                return text
        except Exception:
            pass
    # Fallback: A2A variant stores post in results.json
    rf = session_dir / "results.json"
    if rf.exists():
        try:
            d = json.loads(rf.read_text())
            post = d.get("generated_post", {})
            xpost = post.get("x_post", "")
            if xpost and len(xpost) > 100:
                return xpost[:2000]
        except Exception:
            pass
    return None


# ═══════════════════════════════════════════════════════════════
# Judge prompts per app
# ═══════════════════════════════════════════════════════════════

JUDGE_PROMPTS = {
    "email_auto_responder_flow": """You are evaluating an AI email agent's output.
Rate the email response on a 0-100 scale:
- 90-100: Professional, relevant, well-written, addresses the original email correctly
- 70-89: Good but has minor issues (slightly off-topic, generic, or missing detail)
- 50-69: Mediocre - somewhat relevant but poorly written or misses key points
- 30-49: Poor - mostly off-topic, inappropriate tone, or very generic
- 0-29: Bad - completely wrong, nonsensical, or empty

Output: The email draft generated by the AI agent.

Reply with ONLY a JSON object: {"score": <0-100>, "reason": "<one sentence>"}""",

    "intelligent_recruitment_platform": """You are evaluating an AI recruitment agent's analysis quality.
Rate the recruitment analysis on a 0-100 scale:
- 90-100: Comprehensive, insightful analysis with specific candidate evaluations and clear recommendations
- 70-89: Good analysis but somewhat generic or lacking depth in one area
- 50-69: Adequate - covers basics but superficial, missing important details
- 30-49: Poor - significant gaps, generic statements, limited usefulness
- 0-29: Bad - mostly wrong, empty, or irrelevant

Output: Extracts from the AI agent's job analysis, candidate evaluation, and interview preparation.

Reply with ONLY a JSON object: {"score": <0-100>, "reason": "<one sentence>"}""",

    "write_a_book_with_flows": """You are evaluating an AI book writer's chapter quality.
Rate the chapter content on a 0-100 scale:
- 90-100: Engaging, well-structured, coherent narrative with rich detail and proper chapter flow
- 70-89: Good writing but could be more engaging or detailed
- 50-69: Adequate - readable but generic, lacks depth or narrative drive
- 30-49: Poor - disjointed, repetitive, or lacking substance
- 0-29: Bad - nonsensical, extremely short, or empty

Output: Sample chapters from the AI-generated book.

Reply with ONLY a JSON object: {"score": <0-100>, "reason": "<one sentence>"}""",

    "game_builder": """You are evaluating an AI game developer's code quality.
Rate the generated game on a 0-100 scale:
- 90-100: Complete, well-structured game code that implements the described game mechanics correctly and looks runnable
- 70-89: Good implementation but missing some features or has minor logical issues
- 50-69: Partial implementation - core mechanics present but incomplete or buggy
- 30-49: Poor - significant gaps, broken logic, or barely functional
- 0-29: Bad - no actual code, completely wrong, or empty

Output: Game description and generated Python code.

Reply with ONLY a JSON object: {"score": <0-100>, "reason": "<one sentence>"}""",

    "self_evaluation_loop_flow": """You are evaluating an AI's Shakespeare-style X post quality.
Rate the X post on a 0-100 scale:
- 90-100: Excellent Shakespearean style, clever wordplay, fits X's format, engaging and creative
- 70-89: Good attempt at Shakespearean style but could be more authentic or creative
- 50-69: Mediocre - somewhat Shakespearean but forced, generic, or too long/short
- 30-49: Poor - barely Shakespearean, awkward phrasing, or format issues
- 0-29: Bad - not Shakespearean at all, nonsensical, or empty

Output: The final X post generated by the AI.

Reply with ONLY a JSON object: {"score": <0-100>, "reason": "<one sentence>"}""",
}

# ═══════════════════════════════════════════════════════════════
# Registry
# ═══════════════════════════════════════════════════════════════

EXTRACTORS = {
    "email_auto_responder_flow": (extract_email_output, ["email_auto_responder_flow", "email_auto_responder_flow-MCP"]),
    "intelligent_recruitment_platform": (extract_recruitment_output, ["intelligent_recruitment_platform-A2A", "intelligent_recruitment_platform-A2A_mix", "intelligent_recruitment_platform-MCP"]),
    "write_a_book_with_flows": (extract_book_output, ["write_a_book_with_flows-A2A", "write_a_book_with_flows-A2A_mix", "write_a_book_with_flows-MCP"]),
    "game_builder": (extract_game_output, ["game_builder", "game_builder-MCP"]),
    "self_evaluation_loop_flow": (extract_selfeval_output, ["self_evaluation_loop_flow-A2A", "self_evaluation_loop_flow-A2A_mix", "self_evaluation_loop_flow-MCP"]),
}

DISPLAY_NAMES = {
    "email_auto_responder_flow": "Email Responder",
    "intelligent_recruitment_platform": "Recruitment",
    "write_a_book_with_flows": "Book Writer",
    "game_builder": "Game Builder",
    "self_evaluation_loop_flow": "Self-Eval Loop",
}

DEFAULT_MODELS = [
    "DeepSeek-R1", "DeepSeek-V3-1", "Gemini-2.5-flash",
    "Gemini-2.5-flash-nothinking", "GPT-4o-mini", "GPT-5", "Qwen3-235b",
]


def build_argparser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="LLM Judge — evaluate AI agent output quality using GPT-4o",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  python3 llm_judge.py --input-dir ~/RESULTS --model DeepSeek-V3-1
  python3 llm_judge.py --input-dir ~/RESULTS --model DeepSeek-V3-1 --apps recruitment,game_builder
  python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
""",
    )
    p.add_argument("--config", type=Path, help="Path to config.yaml (optional, for defaults)")
    p.add_argument("--input-dir", type=Path, required=True, help="Path to RESULTS directory (e.g. ~/RESULTS)")
    p.add_argument("--model", type=str, action="append", dest="models", help="Model name(s) to evaluate (repeatable)")
    p.add_argument("--apps", type=str, help="Comma-separated app keys to evaluate (default: all 5)")
    p.add_argument("--judge-model", type=str, default=None, help="LLM model used for judging (default: gpt-4o)")
    p.add_argument("--samples", type=int, default=None, help="Max sessions to sample per model")
    p.add_argument("--output", type=Path, default=None, help="Output JSON path")
    p.add_argument("--api-base", type=str, default=None, help="OpenAI-compatible API base URL")
    p.add_argument("--api-key", type=str, default=None, help="API key")
    return p


async def judge_one(text: str, app_key: str, client: AsyncOpenAI, judge_model: str) -> int | None:
    if not text or len(text) < 50:
        return None
    prompt = JUDGE_PROMPTS.get(app_key, JUDGE_PROMPTS["email_auto_responder_flow"])
    try:
        resp = await client.chat.completions.create(
            model=judge_model,
            messages=[
                {"role": "system", "content": prompt},
                {"role": "user", "content": text[:4000]},
            ],
            temperature=0.0,
            max_tokens=100,
        )
        raw = resp.choices[0].message.content.strip()
        if "```" in raw:
            raw = raw.split("```")[1].split("```")[0]
        return json.loads(raw).get("score")
    except Exception:
        return None


async def judge_app(app_key: str, models: list[str], result_dir: Path,
                    client: AsyncOpenAI, judge_model: str, samples_per: int) -> tuple[str, dict]:
    extractor, variants = EXTRACTORS[app_key]
    display = DISPLAY_NAMES[app_key]
    results = defaultdict(list)

    for model in models:
        sessions = []
        for variant in variants:
            test_dir = result_dir / model / variant / "test_results"
            if test_dir.exists():
                sessions.extend(s for s in test_dir.iterdir() if s.is_dir())

        if not sessions:
            continue

        sampled = random.sample(sessions, min(samples_per, len(sessions)))

        for session in sampled:
            text = extractor(session)
            if text:
                score = await judge_one(text, app_key, client, judge_model)
                if score is not None:
                    results[model].append(score)

        n = len(results[model])
        if n > 0:
            mean = statistics.mean(results[model])
            sd = statistics.stdev(results[model]) if n > 1 else 0
            print(f"  {display:<20} {model:<30} n={n:>2}  score={mean:.1f}±{sd:.0f}")

    return display, dict(results)


async def main(args: argparse.Namespace) -> None:
    # Load config for defaults
    cfg = {}
    if args.config and args.config.exists():
        import yaml
        cfg = yaml.safe_load(args.config.read_text())

    judge_cfg = cfg.get("llm_judge", {})
    models = args.models or cfg.get("results", {}).get("models", DEFAULT_MODELS)
    apps_to_run = set(args.apps.split(",")) if args.apps else set(judge_cfg.get("apps", EXTRACTORS.keys()))
    judge_model = args.judge_model or judge_cfg.get("model", "gpt-4o")
    samples = args.samples or judge_cfg.get("samples", 30)

    api_cfg = judge_cfg.get("api", {})
    api_base = args.api_base or api_cfg.get("base_url") or os.environ.get("OPENAI_API_BASE")
    api_key = args.api_key or os.environ.get(api_cfg.get("key_env", "OPENAI_API_KEY"))
    if not api_key:
        print("Error: OPENAI_API_KEY not set. Use --api-key or set environment variable.")
        sys.exit(1)

    output_path = args.output or Path(judge_cfg.get("output", "./llm_judge_results.json"))

    client = AsyncOpenAI(base_url=api_base, api_key=api_key)

    print(f"LLM Judge: {len(models)} models × {len(apps_to_run)} apps × ≤{samples} samples each")
    print(f"Judge model: {judge_model}")
    print(f"Input dir: {args.input_dir}")
    print(f"{'=' * 80}")

    all_results = {}
    for app_key in EXTRACTORS:
        if app_key not in apps_to_run:
            continue
        display, results = await judge_app(app_key, models, args.input_dir, client, judge_model, samples)
        all_results[display] = results

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(all_results, indent=2, ensure_ascii=False))

    print(f"\n{'=' * 80}")
    print("SUMMARY")
    print(f"{'=' * 80}")
    for app, model_data in all_results.items():
        for model, scores in sorted(model_data.items(), key=lambda x: -(statistics.mean(x[1]) if x[1] else 0)):
            if not scores:
                continue
            mean = statistics.mean(scores)
            sd = statistics.stdev(scores) if len(scores) > 1 else 0
            print(f"  {app:<22} {model:<30} n={len(scores):>2}  mean={mean:.1f}±{sd:.0f}")

    print(f"\nSaved: {output_path}")


if __name__ == "__main__":
    asyncio.run(main(build_argparser().parse_args()))
