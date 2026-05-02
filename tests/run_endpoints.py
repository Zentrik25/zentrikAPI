"""Run a sequence of API endpoint tests defined in a single JSON file.

Usage::

    python tests/run_endpoints.py                      # defaults to tests/endpoints.json
    python tests/run_endpoints.py my_endpoints.json
    python tests/run_endpoints.py --base http://localhost:8000
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

import httpx

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
RESET = "\033[0m"
BOLD = "\033[1m"


def _uuid8() -> str:
    return uuid.uuid4().hex[:8]


_BUILTINS: dict[str, str] = {}


def resolve(value: Any, variables: dict[str, str]) -> Any:
    """Recursively substitute ``{var_name}`` placeholders in strings.

    Built-in generators:
      - ``{uuid}``  → random UUID
      - ``{uuid8}`` → first 8 hex chars of a UUID
    """
    if isinstance(value, str):
        result = value
        # Expand built-in generators first so they can be assigned.
        result = result.replace("{uuid}", str(uuid.uuid4()))
        result = result.replace("{uuid8}", _uuid8())
        for k, v in variables.items():
            result = result.replace(f"{{{k}}}", v)
        return result
    if isinstance(value, dict):
        return {k: resolve(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [resolve(item, variables) for item in value]
    return value


def extract_variables(
    response_json: dict[str, Any], extract_rules: dict[str, str]
) -> dict[str, str]:
    """Pull values out of a JSON response using dotted paths.

    Example rule: ``"agent_id": "data.agent.id"`` → reads ``resp["data"]["agent"]["id"]``.
    """
    extracted: dict[str, str] = {}
    for var_name, json_path in extract_rules.items():
        parts = json_path.split(".")
        current: Any = response_json
        try:
            for part in parts:
                if isinstance(current, dict):
                    current = current[part]
                elif isinstance(current, list):
                    current = current[int(part)]
                else:
                    raise KeyError(part)
            extracted[var_name] = str(current)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            print(
                f"  {YELLOW}⚠ extract '{var_name}' ← '{json_path}' failed: {exc}{RESET}"
            )
    return extracted


def run(definition_path: Path, base_url: str) -> int:
    with open(definition_path, encoding="utf-8") as fh:
        config = json.load(fh)

    base = base_url or config.get("base_url", "http://127.0.0.1:8000")
    variables: dict[str, str] = dict(config.get("variables", {}))
    requests: list[dict[str, Any]] = config.get("requests", [])

    if not requests:
        print("No requests defined.")
        return 1

    print(f"{BOLD}Base URL:{RESET} {base}")
    print(f"{BOLD}Requests:{RESET}  {len(requests)}")
    print("-" * 72)

    passed = 0
    failed = 0
    client = httpx.Client(base_url=base, timeout=30.0)

    for i, step in enumerate(requests, start=1):
        name = step.get("name", f"request-{i}")
        method = step["method"].upper()
        raw_path = step["path"]
        raw_body = step.get("body")
        raw_headers = step.get("headers", {})
        expect_status = step.get("expect_status", 200)

        # Resolve placeholders.
        path = resolve(raw_path, variables)
        body = resolve(raw_body, variables) if raw_body else None
        headers = resolve(raw_headers, variables)

        # Add auth header if we have an access_token.
        if "access_token" in variables:
            headers.setdefault("Authorization", f"Bearer {variables['access_token']}")

        url = f"{base.rstrip('/')}{path}"
        label = f"[{i:02d}/{len(requests)}] {name}"

        try:
            resp = client.request(method=method, url=url, json=body, headers=headers)
        except httpx.RequestError as exc:
            print(f"  {RED}✗{RESET} {label}")
            print(f"      Connection error: {exc}")
            failed += 1
            continue

        ok = resp.status_code == expect_status
        symbol = f"{GREEN}✓{RESET}" if ok else f"{RED}✗{RESET}"
        status_mark = (
            f"{GREEN}{resp.status_code}{RESET}"
            if ok
            else f"{RED}{resp.status_code} (expected {expect_status}){RESET}"
        )

        print(f"  {symbol} {label}  →  {status_mark}")

        if not ok and resp.status_code >= 400:
            try:
                error_body = resp.json()
                print(f"      {YELLOW}{json.dumps(error_body, indent=6)[:300]}{RESET}")
            except Exception:
                print(f"      {resp.text[:300]}")

        # Extract variables from successful responses.
        if ok and "extract" in step:
            try:
                resp_json = resp.json()
                extracted = extract_variables(resp_json, step["extract"])
                variables.update(extracted)
                for k, v in extracted.items():
                    print(f"      → {k} = {v[:50]}{'...' if len(v) > 50 else ''}")
            except Exception as exc:
                print(f"      {YELLOW}⚠ could not parse response as JSON: {exc}{RESET}")

        if ok:
            passed += 1
        else:
            failed += 1

    client.close()

    print("-" * 72)
    total = passed + failed
    color = GREEN if failed == 0 else RED if failed > 0 else RESET
    print(
        f"{BOLD}Result:{RESET} {color}{passed}/{total} passed, {failed} failed{RESET}"
    )

    return 0 if failed == 0 else 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Run endpoint tests from a JSON file")
    parser.add_argument(
        "definition",
        nargs="?",
        type=Path,
        default=Path(__file__).resolve().parent / "endpoints.json",
        help="Path to the endpoint definition JSON (default: tests/endpoints.json)",
    )
    parser.add_argument(
        "--base",
        default=None,
        help="Override base URL (default: from JSON or http://127.0.0.1:8000)",
    )
    args = parser.parse_args()

    definition: Path = args.definition
    if not definition.exists():
        print(f"{RED}File not found:{RESET} {definition}")
        sys.exit(1)

    sys.exit(run(definition, args.base))


if __name__ == "__main__":
    main()
