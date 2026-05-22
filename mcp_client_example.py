#!/usr/bin/env python3
"""Minimal MCP Streamable HTTP client example for DAB.

Usage:
  python mcp_client_example.py
  python mcp_client_example.py --url http://localhost:5000/mcp --describe
    python mcp_client_example.py --list-todos
    python mcp_client_example.py --debug-headers
"""

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from typing import Any, Dict, Optional


class MCPHttpClient:
    def __init__(
        self,
        base_url: str,
        debug_headers: bool = True,
        role: Optional[str] = None,
        extra_headers: Optional[Dict[str, str]] = None,
    ) -> None:
        self.base_url = base_url
        self.debug_headers = debug_headers
        self.role = role
        self.extra_headers = extra_headers or {}
        self.session_id: Optional[str] = None
        self.next_id = 1

    def _post(self, payload: Dict[str, Any], expect_sse_payload: bool = True) -> Dict[str, Any]:
        body = json.dumps(payload).encode("utf-8")
        headers = {
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        if self.role:
            # DAB middleware reads this header to resolve client role.
            headers["X-MS-API-ROLE"] = self.role
        headers.update(self.extra_headers)

        if self.debug_headers:
            print(f"\n[DEBUG] --> POST {self.base_url}")
            print(f"[DEBUG] --> jsonrpc method: {payload.get('method', '(unknown)')}")
            print("[DEBUG] --> request headers:")
            for key, value in headers.items():
                print(f"[DEBUG]     {key}: {value}")

        req = urllib.request.Request(self.base_url, data=body, headers=headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                if self.debug_headers:
                    print(f"[DEBUG] <-- response status: {resp.status}")
                    print("[DEBUG] <-- response headers:")
                    for key, value in resp.headers.items():
                        print(f"[DEBUG]     {key}: {value}")

                if not self.session_id:
                    sid = resp.headers.get("Mcp-Session-Id")
                    if sid:
                        self.session_id = sid

                raw = resp.read().decode("utf-8", errors="replace")
                if not expect_sse_payload and not raw.strip():
                    return {}
                return self._parse_sse_payload(raw)
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            if self.debug_headers:
                print(f"[DEBUG] <-- HTTP error status: {exc.code}")
                print("[DEBUG] <-- HTTP error headers:")
                for key, value in exc.headers.items():
                    print(f"[DEBUG]     {key}: {value}")
            raise RuntimeError(f"HTTP {exc.code}: {details}") from exc

    @staticmethod
    def _parse_sse_payload(raw: str) -> Dict[str, Any]:
        # DAB sends MCP responses in SSE format: lines starting with "data:".
        data_lines = []
        for line in raw.splitlines():
            if line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())

        if not data_lines:
            raise RuntimeError(f"No SSE data payload found. Raw response:\n{raw}")

        combined = "\n".join(data_lines)
        try:
            return json.loads(combined)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"Invalid JSON in SSE data: {combined}") from exc

    def call(self, method: str, params: Optional[Dict[str, Any]] = None, is_notification: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "jsonrpc": "2.0",
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        if not is_notification:
            payload["id"] = self.next_id
            self.next_id += 1

        return self._post(payload, expect_sse_payload=not is_notification)


def _extract_tool_text(result: Dict[str, Any]) -> str:
    content = result.get("result", {}).get("content", [])
    if not content:
        return ""

    first = content[0]
    if isinstance(first, dict) and first.get("type") == "text":
        return str(first.get("text", ""))

    return ""


def _print_todos_from_tool_result(result: Dict[str, Any]) -> None:
    raw_text = _extract_tool_text(result)
    if not raw_text:
        print("\nTodo list response (raw):")
        print(json.dumps(result, indent=2))
        return

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        print("\nTodo list response (text):")
        print(raw_text)
        return

    items = payload.get("items")
    if not isinstance(items, list):
        items = payload.get("result", {}).get("value")
    if not isinstance(items, list):
        print("\nTodo list response (parsed JSON):")
        print(json.dumps(payload, indent=2))
        return

    print("\nTodo records:")
    if not items:
        print("(no records)")
        return

    print("Id | Title | IsCompleted")
    print("---|-------|------------")
    for item in items:
        todo_id = item.get("Id", "")
        title = str(item.get("Title", "")).replace("\n", " ")
        is_completed = item.get("IsCompleted", "")
        print(f"{todo_id} | {title} | {is_completed}")


def _build_easyauth_headers(user: str, roles_csv: str, provider: str) -> Dict[str, str]:
    roles = [r.strip() for r in roles_csv.split(",") if r.strip()]

    claims = [
        {
            "typ": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
            "val": user,
        },
        {
            "typ": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/nameidentifier",
            "val": user,
        },
        {
            "typ": "http://schemas.microsoft.com/identity/claims/objectidentifier",
            "val": f"debug-{user}",
        },
    ]

    for role in roles:
        claims.append(
            {
                "typ": "http://schemas.microsoft.com/ws/2008/06/identity/claims/role",
                "val": role,
            }
        )

    principal = {
        "auth_typ": provider,
        "name_typ": "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/name",
        "role_typ": "http://schemas.microsoft.com/ws/2008/06/identity/claims/role",
        "claims": claims,
    }
    principal_json = json.dumps(principal, separators=(",", ":"))
    principal_b64 = base64.b64encode(principal_json.encode("utf-8")).decode("utf-8")

    return {
        "X-MS-CLIENT-PRINCIPAL": principal_b64,
        "X-MS-CLIENT-PRINCIPAL-ID": f"debug-{user}",
        "X-MS-CLIENT-PRINCIPAL-NAME": user,
        "X-MS-CLIENT-PRINCIPAL-IDP": provider,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Call a DAB MCP endpoint over Streamable HTTP.")
    parser.add_argument("--url", default="http://localhost:5000/mcp", help="MCP endpoint URL")
    parser.add_argument("--describe", action="store_true", help="Also call describe_entities")
    parser.add_argument("--list-todos", action="store_true", help="List Todo records using MCP read_records")
    parser.add_argument(
        "--debug-headers",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Show request and response headers for each MCP call (default: enabled)",
    )
    parser.add_argument(
        "--role",
        default=None,
        help="Custom DAB role sent via X-MS-API-ROLE header (for auth/authz testing)",
    )
    parser.add_argument(
        "--header",
        action="append",
        default=[],
        help="Additional request header in Name:Value format; can be repeated",
    )
    parser.add_argument(
        "--easyauth-user",
        default=None,
        help="Emulate App Service EasyAuth principal for this username",
    )
    parser.add_argument(
        "--easyauth-roles",
        default="",
        help="Comma-separated roles to include in emulated EasyAuth claims",
    )
    parser.add_argument(
        "--easyauth-provider",
        default="aad",
        help="Value for auth provider in emulated EasyAuth principal (default: aad)",
    )
    args = parser.parse_args()

    extra_headers: Dict[str, str] = {}
    for raw_header in args.header:
        if ":" not in raw_header:
            raise ValueError(f"Invalid --header value '{raw_header}'. Use Name:Value")
        name, value = raw_header.split(":", 1)
        extra_headers[name.strip()] = value.strip()

    if args.easyauth_user:
        extra_headers.update(
            _build_easyauth_headers(
                user=args.easyauth_user,
                roles_csv=args.easyauth_roles,
                provider=args.easyauth_provider,
            )
        )

    client = MCPHttpClient(
        args.url,
        debug_headers=args.debug_headers,
        role=args.role,
        extra_headers=extra_headers,
    )

    init_result = client.call(
        "initialize",
        {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {"name": "python-mcp-example", "version": "1.0.0"},
        },
    )
    print("Initialize response:")
    print(json.dumps(init_result, indent=2))

    # Optional spec notification after initialize.
    _ = client.call("notifications/initialized", {}, is_notification=True)

    tools_result = client.call("tools/list", {})
    print("\nTools list response:")
    print(json.dumps(tools_result, indent=2))

    if args.describe:
        describe_result = client.call("tools/call", {"name": "describe_entities", "arguments": {}})
        print("\nDescribe entities response:")
        print(json.dumps(describe_result, indent=2))

    if args.list_todos:
        list_result = client.call(
            "tools/call",
            {
                "name": "read_records",
                "arguments": {
                    "entity": "Todo",
                    "orderby": ["Id asc"],
                    "first": 100,
                },
            },
        )
        _print_todos_from_tool_result(list_result)

    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:  # Keep example friendly for quick debugging.
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
