#!/usr/bin/env python3
"""Minimal MCP stdio client used to exercise an MCP server end-to-end.

Speaks the real MCP stdio transport (newline-delimited JSON-RPC 2.0):
  initialize -> notifications/initialized -> tools/list -> tools/call ...

Usage: python3 mcp_driver.py <spec.json>
where spec.json = {"command": str, "args": [..], "env": {..}, "calls": [{"name":..,"arguments":{..}}]}
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time


def main() -> None:
    spec = json.load(open(sys.argv[1]))
    env = {**os.environ, **spec.get("env", {})}
    proc = subprocess.Popen(
        [spec["command"], *spec.get("args", [])],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, bufsize=1, env=env,
    )
    out_q: queue.Queue = queue.Queue()
    threading.Thread(target=lambda: [out_q.put(l) for l in proc.stdout], daemon=True).start()
    threading.Thread(target=lambda: [None for _ in proc.stderr], daemon=True).start()  # drain stderr

    def send(obj: dict) -> None:
        proc.stdin.write(json.dumps(obj) + "\n")
        proc.stdin.flush()

    def recv(want_id: int, timeout: float = 60.0) -> dict:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                line = out_q.get(timeout=deadline - time.time())
            except queue.Empty:
                break
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue  # skip non-JSON log lines
            if msg.get("id") == want_id:
                return msg
        raise TimeoutError(f"no response to id={want_id}")

    def show(title: str, obj: dict, limit: int = 1400) -> None:
        s = json.dumps(obj, indent=2)
        if len(s) > limit:
            s = s[:limit] + f"\n  ... [truncated {len(s) - limit} chars]"
        print(f"\n----- {title} -----\n{s}")

    # 1) initialize
    send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
          "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                     "clientInfo": {"name": "mcp-driver", "version": "0.1"}}})
    init = recv(1)
    info = init.get("result", {}).get("serverInfo", {})
    print(f"### connected: {info.get('name')} v{info.get('version')} "
          f"(protocol {init.get('result', {}).get('protocolVersion')})")
    send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    # 2) tools/list
    send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    tools = recv(2).get("result", {}).get("tools", [])
    print(f"\n### {len(tools)} tools exposed:")
    for t in tools:
        print(f"  - {t['name']}: {t.get('description','').splitlines()[0][:90]}")

    # 3) tools/call for each requested call
    rid = 10
    for call in spec.get("calls", []):
        rid += 1
        show(f"CALL tools/call {call['name']}({json.dumps(call.get('arguments', {}))})",
             {"name": call["name"], "arguments": call.get("arguments", {})})
        send({"jsonrpc": "2.0", "id": rid, "method": "tools/call",
              "params": {"name": call["name"], "arguments": call.get("arguments", {})}})
        try:
            resp = recv(rid)
            show("RESULT", resp.get("result", resp))
        except TimeoutError as e:
            print(f"  !! {e}")

    proc.terminate()


if __name__ == "__main__":
    main()
