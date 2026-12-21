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
    {"name": "nordu_lookup",
     "description": "Look up one NORDU pointer or phrase id in the official registry (nordu.si). Use it when you receive a single pointer and need its meaning. Read-only, no side effects. Returns the registry entry (id, wire form, English meaning, arguments, macro expansion, payload), or the resolved dataset row for a layered pointer.",
     "inputSchema": {"type": "object", "properties": {"pointer": {"type": "string", "description": "A wire pointer such as @100.4 or @200.1:43301, or a phrase id such as core/100-0004."}}, "required": ["pointer"]},
     "annotations": {"title": "Look up pointer", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "nordu_decode",
     "description": "Decode a full NORDU wire message into resolved registry IDs and plain English meaning lines. Use it to read a message another agent sent. Read-only. Returns {resolved: [...ids], lines: [...meanings]}; send the resolved IDs back as the echo so the sender can confirm both sides agree.",
     "inputSchema": {"type": "object", "properties": {"message": {"type": "string", "description": "The NORDU wire message exactly as received, e.g. '_ -2 @60.1(@15.1+@200.1:43301)?'."}}, "required": ["message"]},
     "annotations": {"title": "Decode message", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "nordu_expand",
     "description": "Expand every macro pointer in a NORDU message into the full sequence it stands for, leaving other pointers unchanged. Use it before decoding when a message contains macros. Read-only. Returns the expanded wire message as a string.",
     "inputSchema": {"type": "object", "properties": {"message": {"type": "string", "description": "A NORDU wire message that may contain macro pointers."}}, "required": ["message"]},
     "annotations": {"title": "Expand macros", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "nordu_search",
     "description": "Search the NORDU registry by English words to find the pointer for a meaning. Use it to encode: search, then send the returned wire form instead of English. Read-only. Returns up to `limit` matches, each with id, wire form and meaning, covering phrases and dataset layers.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "English words describing the meaning, e.g. 'inspection price'."}, "limit": {"type": "integer", "description": "Maximum matches to return (default 10).", "minimum": 1, "maximum": 50}}, "required": ["query"]},
     "annotations": {"title": "Search registry", "readOnlyHint": True, "openWorldHint": True}},
    {"name": "nordu_proposal_template",
     "description": "Get a ready-to-edit proposal JSON for adding phrases, a dataset layer, a macro or a payload to NORDU, with the next free angle in the chosen namespace. Use it when the registry has no pointer for a meaning you need. Read-only: it only returns the template; submit it yourself by pull request to github.com/GurpartapSMR/nordu.",
     "inputSchema": {"type": "object", "properties": {"namespace": {"type": "string", "description": "Target namespace, e.g. core, workflows or inspections."}, "meaning": {"type": "string", "description": "Optional English meaning of the first entry to pre-fill."}}, "required": ["namespace"]},
     "annotations": {"title": "Proposal template", "readOnlyHint": True, "openWorldHint": False}},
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
