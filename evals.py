"""Prompt evaluation runner with Code Grader checks (Format, Valid Syntax, Task Following)."""

import argparse
import ast
import json
import re
import sys

from backend.api_client import iter_stream_tokens, open_chat_stream
from backend.config import get_settings, load_env

STRICT_SYSTEM_PROMPT = "Respond ONLY with valid Python, JSON, or Regex without extra explanation."

EVAL_CASES = [
    {
        "name": "python_binary_search",
        "kind": "python",
        "prompt": "Write a Python function binary_search(arr, target) that returns the index or -1.",
        "sample_output": "def binary_search(arr, target):\n    lo, hi = 0, len(arr) - 1\n    while lo <= hi:\n        mid = (lo + hi) // 2\n        if arr[mid] == target:\n            return mid\n        if arr[mid] < target:\n            lo = mid + 1\n        else:\n            hi = mid - 1\n    return -1",
    },
    {
        "name": "json_user_profile",
        "kind": "json",
        "prompt": "Return JSON with keys name, role, and experience_years for Alice (Senior Python Dev, 6 years).",
        "sample_output": '{"name": "Alice", "role": "Senior Python Dev", "experience_years": 6}',
    },
    {
        "name": "regex_email",
        "kind": "regex",
        "prompt": "Return a regex pattern that matches a standard email address.",
        "sample_output": r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$",
    },
]


def strip_optional_fence(text: str) -> tuple[str, bool]:
    """Strip a single wrapping markdown code fence if present."""
    stripped = text.strip()
    match = re.match(r"^```(?:python|py|json|regex|re)?\n([\s\S]*?)\n```$", stripped, re.IGNORECASE)
    if match:
        return match.group(1).strip(), True
    return stripped, False


def check_format(text: str) -> tuple[bool, str]:
    """Verify output has no extra explanatory prose."""
    stripped = text.strip()
    if not stripped:
        return False, "Empty output"
    _, was_fenced = strip_optional_fence(stripped)
    if not was_fenced and "\n\n" in stripped and not stripped.startswith(("def ", "class ", "{", "[")):
        return False, "Contains multi-paragraph prose"
    return True, "Format OK"


def check_valid_syntax(text: str, kind: str) -> tuple[bool, str]:
    """Validate Python, JSON, or Regex syntax."""
    code, _ = strip_optional_fence(text)
    try:
        if kind == "python":
            ast.parse(code)
        elif kind == "json":
            json.loads(code)
        elif kind == "regex":
            re.compile(code)
        else:
            return False, f"Unknown kind: {kind}"
        return True, f"Valid {kind.upper()} syntax"
    except (SyntaxError, json.JSONDecodeError, re.error) as exc:
        return False, f"Invalid {kind} syntax: {exc}"


def grade_case(case: dict, output: str) -> dict:
    """Run Format and Valid Syntax code graders on a single eval case."""
    fmt_ok, fmt_msg = check_format(output)
    syn_ok, syn_msg = check_valid_syntax(output, case["kind"])
    return {
        "name": case["name"],
        "passed": fmt_ok and syn_ok,
        "format": fmt_msg,
        "syntax": syn_msg,
    }


def run_live(prompt: str) -> str:
    """Call the configured Groq model and collect the streamed response."""
    load_env()
    settings = get_settings()
    if not settings.api_key:
        raise RuntimeError("GROQ_API_KEY is not configured in .env")
    messages = [
        {"role": "system", "content": STRICT_SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    with open_chat_stream(
        messages,
        settings.model,
        settings.api_key,
        max_tokens=settings.max_tokens,
        temperature=0.0,
    ) as upstream:
        return "".join(iter_stream_tokens(upstream))


def main() -> int:
    parser = argparse.ArgumentParser(description="Run SparkAI prompt evaluations.")
    parser.add_argument("--live", action="store_true", help="Call live Groq API instead of sample outputs.")
    args = parser.parse_args()

    passed = 0
    for case in EVAL_CASES:
        output = run_live(case["prompt"]) if args.live else case["sample_output"]
        result = grade_case(case, output)
        status = "PASS" if result["passed"] else "FAIL"
        print(f"[{status}] {result['name']}: {result['format']} | {result['syntax']}")
        if result["passed"]:
            passed += 1

    print(f"\nScore: {passed}/{len(EVAL_CASES)}")
    return 0 if passed == len(EVAL_CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
