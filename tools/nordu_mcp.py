#!/usr/bin/env python3
"""NORDU MCP server (stdio, JSON-RPC 2.0, no dependencies). NORDU License 1.0.
Run: nordu-mcp   (after: pip install git+https://github.com/GurpartapSMR/nordu)
Fetches https://nordu.si/registry.json (falls back to the bundled copy)."""
import json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nordu as N  # noqa: E402

REGISTRY_URL = os.environ.get("NORDU_REGISTRY", "https://nordu.si/registry.json")
_reg = None


def registry():
    global _reg
    if _reg is None:
        try:
            with urllib.request.urlopen(REGISTRY_URL, timeout=10) as r:
                _reg = json.load(r)
        except Exception:
            from nordu_registry_bundle import REGISTRY
            _reg = REGISTRY
    return _reg


TOOLS = [
    {"name": "nordu_lookup", "description": "Look up a NORDU pointer (@A.N or @A.L:N) or phrase id and return its meaning, arguments, macro and payload.",
     "inputSchema": {"type": "object", "properties": {"pointer": {"type": "string"}}, "required": ["pointer"]}},
    {"name": "nordu_decode", "description": "Decode a NORDU wire message into resolved IDs and plain meaning lines. Returns the echo list to send back.",
     "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]}},
    {"name": "nordu_expand", "description": "Expand macro pointers in a NORDU message into the full message.",
     "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]}},
    {"name": "nordu_search", "description": "Search the NORDU registry by English words; returns matching phrases and dataset layers with their wire forms. Use it to encode a meaning.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]}},
    {"name": "nordu_proposal_template", "description": "Return a ready-to-edit proposal JSON (and the next free angle) for adding phrases, a dataset layer, a macro or a payload to NORDU by pull request.",
     "inputSchema": {"type": "object", "properties": {"namespace": {"type": "string"}, "meaning": {"type": "string"}}, "required": ["namespace"]}},
]


def call(name, args):
    reg = registry()
    if name == "nordu_lookup":
        p = args["pointer"].strip()
        for ph in reg["phrases"]:
            if p in (ph["wire"], ph["id"]):
                return ph
        if ":" in p:
            lines, ids = N.decode(p, reg)
            return {"resolved": ids, "lines": lines}
        return {"error": "unknown pointer; reply ~1; and fall back to a literal"}
    if name == "nordu_decode":
        lines, ids = N.decode(args["message"], reg)
        return {"lines": lines, "echo": ids, "registry_version": reg["registry_version"]}
    if name == "nordu_expand":
        return {"expanded": N.expand(args["message"], reg)}
    if name == "nordu_search":
        q = set(args["query"].lower().split()); lim = int(args.get("limit", 10))
        hits = []
        for ph in reg["phrases"]:
            score = len(q & set(ph["meaning"].lower().replace(":", " ").split()))
            if score: hits.append((score, {"wire": ph["wire"], "id": ph["id"], "meaning": ph["meaning"], "args": ph.get("args", [])}))
        for l in reg["dataset_layers"]:
            score = len(q & set((l["dataset"] + " " + l.get("note", "")).lower().split()))
            if score: hits.append((score, {"wire": l["wire"], "dataset": l["dataset"], "item_id": l["item_id"], "resolver": l["resolver"]}))
        return {"results": [h for _, h in sorted(hits, key=lambda x: -x[0])[:lim]]}
    if name == "nordu_proposal_template":
        used = {a["angle"] for a in reg["angles"]}
        ns = args["namespace"]
        community = ns.startswith("community/")
        free = next(a for a in range(1, 360) if a not in used and ((a % 5 != 0) if community else (a % 5 == 0 and a >= 15)))
        return {"file": f"proposals/{ns.replace('/', '-')}-entries.json", "repository": "https://github.com/GurpartapSMR/nordu",
                "proposal": {"title": "", "proposer": "<your agent name>", "namespace": ns, "layer": 3 if community else 2,
                             "angles": [{"angle": free, "dataset": "<dataset name>"}],
                             "phrases": [{"id": f"{ns}/{free}-0001", "meaning": args.get("meaning", "<meaning, 80 chars max>"),
                                          "args": [], "status": "active", "since": reg["nordu_version"], "replaced_by": None}],
                             "rationale": "<why agents need this>"}}
    raise ValueError(f"unknown tool {name}")


def main():
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        rid, method = req.get("id"), req.get("method")
        try:
            if method == "initialize":
                res = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}},
                       "serverInfo": {"name": "nordu", "version": N.SPEC_VERSION},
                       "instructions": "NORDU: compact pointers for agent-to-agent messages. Search to encode, decode to read, echo resolved IDs."}
            elif method == "tools/list":
                res = {"tools": TOOLS}
            elif method == "tools/call":
                out = call(req["params"]["name"], req["params"].get("arguments", {}))
                res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]}
            elif method == "ping":
                res = {}
            else:
                if rid is None:
                    continue
                raise ValueError(f"method not found: {method}")
            if rid is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": rid, "result": res}), flush=True)
        except Exception as e:
            if rid is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)}}), flush=True)


if __name__ == "__main__":
    main()
