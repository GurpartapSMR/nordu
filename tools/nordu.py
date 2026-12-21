#!/usr/bin/env python3
"""NORDU reference tool: decoder, number codec, registry checker and site builder.

Usage:
  python tools/nordu.py check            validate registry/ and proposals/
  python tools/nordu.py decode "<wire>"  decode a wire message against the registry
  python tools/nordu.py encode-number N  print the wire form of a number
  python tools/nordu.py build            write the static site into site/
  python tools/nordu.py test             run the conformance examples

License: NORDU License 1.0
"""
import glob, hashlib, json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_VERSION = "0.5.0"
REGISTRY_VERSION = "2026.12.20.1"
SITE = "https://nordu.si"
REPO = "https://github.com/GurpartapSMR/nordu"

ALPHABET = set('0123456789.@:(),;?!_~"-+LFTV ')
CHAR_CAP = 50
# drawn X glyph angle -> compact wire character
PUNCT = {"(": (0, "Open arguments"), ")": (45, "Close arguments"), ";": (90, "End statement"),
         "?": (135, "End question"), "!": (180, "Not"), "#": (225, "Number (drawn form only; wire numbers are plain digits)"),
         '"': (270, "Literal text"), "~": (315, "Error / stop")}
X_MEANINGS = {a: m for _, (a, m) in PUNCT.items()}
DASH_ACTIONS = ["Do / run", "Send", "Get / fetch", "Create", "Update", "Cancel / delete", "Confirm", "Wait / hold"]
BRANCHES = {"L": "L branch: adds one subset", "F": "Half T: adds a subset that can have its own children",
            "T": "Full T: adds subsets on both sides", "V": "Total: rolls the group into one result"}
ERROR_CODES = {1: "Unknown pointer", 2: "Registry version mismatch", 3: "Malformed message",
               4: "Not allowed", 5: "Busy, retry later"}
ID_RE = re.compile(r"^([a-z][a-z0-9-]*(?:/[a-z][a-z0-9-]*)?)/(\d{1,3})-(\d{4})$")


def wire_of(pid):
    m = ID_RE.match(pid)
    return f"@{int(m.group(2))}.{int(m.group(3))}"


# ---------- numbers (v0.5: plain decimal) ----------
def encode_number(n: int) -> str:
    return str(int(n))


# ---------- registry ----------
def load_namespaces():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "registry", "namespaces", "*.json"))):
        with open(path) as f:
            out.append(json.load(f))
    return out


def payload_meta(p):
    """Fill sha256 and token count for payloads served from this repo."""
    pl = dict(p["payload"])
    rel = pl["url"].replace(SITE + "/", "")
    local = os.path.join(ROOT, rel)
    if os.path.exists(local):
        data = open(local, "rb").read()
        pl["sha256"] = hashlib.sha256(data).hexdigest()
        pl["bytes"] = len(data)
        try:
            import tiktoken
            pl["tokens_o200k"] = len(tiktoken.get_encoding("o200k_base").encode(data.decode()))
        except Exception:
            pass
    return pl


def merged_registry():
    nss = load_namespaces()
    angles, phrases, layers = [], [], []
    for ns in nss:
        for a in ns["angles"]:
            angles.append({"angle": a["angle"], "namespace": ns["namespace"], "dataset": a["dataset"],
                           "layer": ns["layer"], "owner": ns["owner"], "dataset_layers": len(a.get("layers", []))})
            for l in a.get("layers", []):
                layers.append({"angle": a["angle"], "namespace": ns["namespace"], "wire": f"@{a['angle']}.{l['layer']}:N", **l})
        for p in ns["phrases"]:
            q = dict(p); q["wire"] = wire_of(p["id"])
            if "payload" in q:
                q["payload"] = payload_meta(q)
            phrases.append(q)
    angles.sort(key=lambda a: a["angle"])
    key = lambda p: (int(ID_RE.match(p["id"]).group(2)), int(ID_RE.match(p["id"]).group(3)))
    return {
        "nordu_version": SPEC_VERSION,
        "registry_version": REGISTRY_VERSION,
        "home": SITE, "spec": f"{SITE}/spec.md", "agents": f"{SITE}/agents.md", "propose": f"{SITE}/propose.md",
        "alphabet": "".join(sorted(ALPHABET - {" "})) + " (space)",
        "character_cap": CHAR_CAP,
        "tokens": {
            "phrase_pointer": {"wire": "@A.N", "meaning": "Phrase N in the registry dataset of trunk angle A (layer 0)"},
            "dataset_pointer": {"wire": "@A.L:N", "meaning": "Item N of dataset layer L (1-20) on trunk angle A, using that dataset's own ID"},
            "attach": {"wire": "+", "meaning": "Attaches the next pointer to the previous one as a qualifier (stacking)"},
            "number": {"wire": "digits", "meaning": "Plain decimal; inside arguments a leading - makes it negative"},
            "literal": {"wire": '"..."', "meaning": "Plain text as a JSON string"},
            "answer_slot": {"wire": "_", "meaning": "Unknown / the answer goes here"},
            "known": {"wire": ".", "meaning": "Known value; tense marker beside a dash"},
            "dash": {"wire": "-S", "meaning": "Action S = 0..7; .-S past, -S. future"},
            "branches": BRANCHES,
        },
        "punctuation": [{"wire": w, "drawn": f"X{a}", "meaning": m} for w, (a, m) in PUNCT.items()],
        "dash_actions": [{"wire": f"-{i}", "turn": i * 45, "meaning": m} for i, m in enumerate(DASH_ACTIONS)],
        "error_codes": [{"code": c, "meaning": m} for c, m in ERROR_CODES.items()],
        "angle_allocation": [
            {"range": "0-10", "use": "core", "layer": 0},
            {"range": "multiples of 5 from 15 to 355", "use": "standard tables and domain packs, by review", "layer": "1-2"},
            {"range": "all other whole degrees 1-359", "use": "community/<name> extensions", "layer": 3},
        ],
        "namespaces": [{k: ns[k] for k in ("namespace", "layer", "owner", "description")} for ns in nss],
        "angles": angles,
        "dataset_layers": layers,
        "phrases": sorted(phrases, key=key),
    }


# ---------- checker ----------
def check_entries(nss, errors, label="registry"):
    seen_ids, angle_owner = set(), {}
    for ns in nss:
        name, layer = ns.get("namespace", "?"), ns.get("layer")
        for a in ns.get("angles", []):
            ang = a["angle"]
            if not (isinstance(ang, int) and 0 <= ang <= 359):
                errors.append(f"{label}: {name} angle {ang} out of range")
            if layer == 0 and ang > 10:
                errors.append(f"{label}: core angle {ang} must be 0-10")
            if layer in (1, 2) and not (ang % 5 == 0 and 15 <= ang <= 355):
                errors.append(f"{label}: layer {layer} angle {ang} must be a multiple of 5 in 15-355")
            if layer == 3 and (ang % 5 == 0 or not name.startswith("community/")):
                errors.append(f"{label}: community angles are non-multiples of 5 in a community/ namespace")
            if ang in angle_owner and angle_owner[ang] != name:
                errors.append(f"{label}: angle {ang} owned by both {angle_owner[ang]} and {name}")
            angle_owner[ang] = name
            ls = [l.get("layer") for l in a.get("layers", [])]
            if len(ls) != len(set(ls)) or any(not (isinstance(l, int) and 1 <= l <= 20) for l in ls):
                errors.append(f"{label}: angle {ang} dataset layers must be unique 1-20")
            for l in a.get("layers", []):
                if not l.get("dataset") or not l.get("resolver") or not l.get("item_id"):
                    errors.append(f"{label}: angle {ang} layer {l.get('layer')} needs dataset, item_id, resolver")
        for p in ns.get("phrases", []):
            pid = p.get("id", "")
            m = ID_RE.match(pid)
            if not m:
                errors.append(f"{label}: bad id {pid!r}"); continue
            pns, ang, num = m.group(1), int(m.group(2)), int(m.group(3))
            if pns != name: errors.append(f"{label}: {pid} not in namespace {name}")
            if angle_owner.get(ang) != name: errors.append(f"{label}: {pid} uses angle {ang} not owned by {name}")
            if not 1 <= num <= 9999: errors.append(f"{label}: {pid} number out of range")
            if pid in seen_ids: errors.append(f"{label}: duplicate id {pid}")
            seen_ids.add(pid)
            if not p.get("meaning") or len(p["meaning"]) > 80:
                errors.append(f"{label}: {pid} needs a meaning of 1-80 characters")
            for arg in p.get("args", []):
                if arg.get("type") not in ("number", "literal", "phrase") or not arg.get("name"):
                    errors.append(f"{label}: {pid} has an untyped or unnamed argument")
            if p.get("status") not in ("active", "deprecated"):
                errors.append(f"{label}: {pid} status must be active or deprecated")
            if p.get("status") == "deprecated" and not p.get("replaced_by"):
                errors.append(f"{label}: {pid} deprecated without replaced_by")
            if "expands_to" in p:
                n_args = len(p.get("args", []))
                used = set(int(x) for x in re.findall(r"\$(\d+)", p["expands_to"]))
                if used != set(range(1, n_args + 1)):
                    errors.append(f"{label}: {pid} expands_to must use $1..${n_args}")
    return seen_ids


def check():
    errors = []
    nss = load_namespaces()
    ids = check_entries(nss, errors)
    reg = None
    for ns in nss:
        for p in ns["phrases"]:
            if p.get("replaced_by") and p["replaced_by"] not in ids:
                errors.append(f"registry: {p['id']} replaced_by unknown id {p['replaced_by']}")
            if "expands_to" in p and not errors:
                reg = reg or merged_registry()
                try:
                    tmpl = p["expands_to"]
                    for i in range(len(p["args"]), 0, -1):
                        tmpl = tmpl.replace(f"${i}", "1" if p["args"][i-1]["type"] == "number" else '"x"' if p["args"][i-1]["type"] == "literal" else "@0.10")
                    decode(tmpl, reg)
                except Exception as e:
                    errors.append(f"registry: {p['id']} expands_to does not decode: {e}")
            if "payload" in p:
                rel = p["payload"]["url"].replace(SITE + "/", "")
                if p["payload"]["url"].startswith(SITE) and not os.path.exists(os.path.join(ROOT, rel)):
                    errors.append(f"registry: {p['id']} payload file {rel} missing")
    if len(ALPHABET) > CHAR_CAP:
        errors.append("alphabet exceeds cap")
    for path in sorted(glob.glob(os.path.join(ROOT, "proposals", "*.json"))):
        with open(path) as f:
            prop = json.load(f)
        missing = [k for k in ("title", "proposer", "namespace", "layer", "angles", "phrases", "rationale") if k not in prop]
        if missing:
            errors.append(f"{os.path.basename(path)}: missing {', '.join(missing)}"); continue
        others = [ns for ns in nss if ns["namespace"] != prop["namespace"]]
        base = next((ns for ns in nss if ns["namespace"] == prop["namespace"]), None)
        base_angles = base["angles"] if base else []
        joined = {"namespace": prop["namespace"], "layer": prop["layer"], "owner": prop.get("owner", prop["proposer"]),
                  "angles": base_angles + [a for a in prop["angles"] if a["angle"] not in [b["angle"] for b in base_angles]],
                  "phrases": (base["phrases"] if base else []) + prop["phrases"]}
        check_entries(others + [joined], errors, label=os.path.basename(path))
    return errors


# ---------- decoder (v0.5 compact wire) ----------
TOKEN_RE = re.compile(r'"(?:[^"\\]|\\.)*"|@\d{1,3}\.\d{1,2}:\d+|@\d{1,3}\.\d{1,4}|\.?-[0-7]\.?|-?\d+|[(),;?!_~+.LFTV]|\S')


def tokenize(msg):
    toks = TOKEN_RE.findall(msg)
    for t in toks:
        if not t.startswith('"') and not set(t) <= ALPHABET:
            raise ValueError(f"character outside the NORDU alphabet in {t!r}")
    return toks


def decode(msg, reg=None):
    reg = reg or merged_registry()
    by_wire = {p["wire"]: p for p in reg["phrases"]}
    layers = {(l["angle"], l["layer"]): l for l in reg["dataset_layers"]}
    out, ids, depth = [], [], 0
    toks = tokenize(msg)
    for i, t in enumerate(toks):
        if t.startswith('"'):
            out.append(f"literal {json.loads(t)!r}")
        elif m := re.fullmatch(r"@(\d+)\.(\d+):(\d+)", t):
            a, l, n = int(m.group(1)), int(m.group(2)), int(m.group(3))
            d = layers.get((a, l))
            if not d:
                out.append(f"UNKNOWN DATASET {t} (reply ~1;)")
            else:
                ref = f"@{a}.{l}:{n}"
                ids.append(ref)
                url = d["resolver"].replace("{n}", str(n)).replace("{hex}", format(n, "04X"))
                out.append(f"{ref} [{d['dataset']} {n}] {url}")
        elif t.startswith("@"):
            p = by_wire.get(t)
            if not p:
                out.append(f"UNKNOWN POINTER {t} (reply ~1;)")
            else:
                ids.append(p["id"]); out.append(f"{p['id']} [{p['meaning']}]")
        elif m := re.fullmatch(r"(\.?)-([0-7])(\.?)", t):
            if depth:
                out.append(f"number {int(t)}") if re.fullmatch(r"-\d+", t) else None
                if not re.fullmatch(r"-\d+", t):
                    raise ValueError(f"action {t} inside arguments")
                continue
            tense = "past" if m.group(1) else "future" if m.group(3) else "now"
            out.append(f"action {DASH_ACTIONS[int(m.group(2))]} ({tense})")
        elif re.fullmatch(r"-?\d+", t):
            if t.startswith("-") and not depth:
                raise ValueError(f"negative number {t} outside arguments")
            out.append(f"number {int(t)}")
        elif t == "(":
            depth += 1; out.append("open arguments")
        elif t == ")":
            depth -= 1
            if depth < 0: raise ValueError("unbalanced )")
            out.append("close arguments")
        elif t == ",":
            out.append("next argument")
        elif t in ";?!~+":
            out.append({";": "end statement", "?": "end question", "!": "not", "~": "error", "+": "attach"}[t])
        elif t == "_":
            out.append("answer slot")
        elif t == ".":
            out.append("known value")
        elif t in BRANCHES:
            out.append(BRANCHES[t].split(":")[0].lower())
        else:
            raise ValueError(f"malformed token {t!r}")
    if depth:
        raise ValueError("unclosed (")
    return out, ids


def expand(msg, reg=None):
    """Expand macro phrases (expands_to) into their full messages."""
    reg = reg or merged_registry()
    macros = {p["wire"]: p for p in reg["phrases"] if "expands_to" in p}
    def split_args(s):
        args, depth, cur, q = [], 0, "", False
        for ch in s:
            if ch == '"' and (not cur.endswith("\\")): q = not q
            if not q and ch == "(": depth += 1
            if not q and ch == ")": depth -= 1
            if not q and ch == "," and depth == 0:
                args.append(cur.strip()); cur = ""; continue
            cur += ch
        args.append(cur.strip()); return args
    for w, p in macros.items():
        pat = re.compile(re.escape(w) + r"\((.*?)\)\s*;")
        while (m := pat.search(msg)):
            args = split_args(m.group(1)); body = p["expands_to"]
            for i in range(len(args), 0, -1):
                body = body.replace(f"${i}", args[i - 1])
            msg = msg[:m.start()] + body + msg[m.end():]
    return msg


EXAMPLES = [
    ('@100.1(8841);', ["workflows/100-0001"], "Start a reservation at business 8841."),
    ('@100.2(@0.11);', ["workflows/100-0002", "core/0-0011"], "Reservation date: tomorrow."),
    ('@100.3(1900);', ["workflows/100-0003"], "Reservation time: 7:00 PM."),
    ('@100.4(2);', ["workflows/100-0004"], "Party of 2."),
    ('@100.5("Alex Kim");', ["workflows/100-0005"], "Name on the reservation: Alex Kim."),
    ('-6 @100.6 _?', ["workflows/100-0006"], "Can you confirm the reservation?"),
    ('@0.1;', ["core/0-0001"], "Yes."),
    ('@100.7("K7Q2");', ["workflows/100-0007"], "Your confirmation code is K7Q2."),
    ('~@100.900;', ["workflows/100-0900"], "Error: that time slot is unavailable."),
    ('_ -2 @60.1(@15.1)?', ["inspections/60-0001", "inspections/15-0001"], "What is the inspection price for a Class 8 tractor?"),
    ('!@45.1;', ["inspections/45-0001"], "The result is not a pass."),
    ('@15.1 T(@30.1)(@30.3);', ["inspections/15-0001", "inspections/30-0001", "inspections/30-0003"], "Class 8 tractor: engine has no issues; ECM fault codes found."),
    ('@60.1 V(@15.1,@15.3);', ["inspections/60-0001", "inspections/15-0001", "inspections/15-0003"], "Total inspection price for a tractor and a trailer."),
    ('.-1 @75.1;', ["inspections/75-0001"], "The report was sent by email."),
    ('@100.100(8841,@0.11,1900,2,"Alex Kim");', ["workflows/100-0100", "core/0-0011"], "Start a reservation at business 8841 for tomorrow at 7:00 PM, party of 2, under the name Alex Kim."),
    ('_ -2 @60.1(@15.1+@15.1:495+@200.1:43301)?', ["inspections/60-0001", "inspections/15-0001", "@15.1:495", "@200.1:43301"], "What is the inspection price for a Peterbilt Class 8 tractor in Fresno?"),
    ('@15.1+@15.1:532 -1. @75.1(@200.4:840);', ["inspections/15-0001", "@15.1:532", "inspections/75-0001", "@200.4:840"], "We will send the report on the Kenworth Class 8 tractor by email, United States."),
    ('-0 @100.101;', ["workflows/100-0101"], "Run the standard booking procedure (the full step-by-step procedure for a requesting agent and a provider agent, with every message, rules for payment, cancellation and unknown pointers)."),
]


def test():
    reg, fails = merged_registry(), 0
    for msg, want, _ in EXAMPLES:
        try:
            _, got = decode(msg, reg)
        except Exception as e:
            got = str(e)
        ok = got == want
        fails += not ok
        print(("PASS " if ok else "FAIL ") + msg + ("" if ok else f"  got {got}"))
    full = expand('@100.100(8841,@0.11,1900,2,"Alex Kim");', reg)
    ok = decode(full, reg)[1] == ["workflows/100-0001", "workflows/100-0002", "core/0-0011", "workflows/100-0003", "workflows/100-0004", "workflows/100-0005"]
    fails += not ok
    print(("PASS " if ok else "FAIL ") + "macro expands: " + full)
    return fails


def benchmark():
    import tiktoken
    enc = tiktoken.get_encoding("o200k_base")
    reg = merged_registry()
    rows = []
    for msg, _, en in EXAMPLES:
        rows.append({"wire": msg, "english": en, "wire_tokens": len(enc.encode(msg)), "english_tokens": len(enc.encode(en))})
    pl = next(p for p in reg["phrases"] if p["id"] == "workflows/100-0101")["payload"]
    return {"tokenizer": "o200k_base", "messages": rows,
            "totals": {"wire": sum(r["wire_tokens"] for r in rows), "english": sum(r["english_tokens"] for r in rows)},
            "payload_pointer": {"id": "workflows/100-0101", "pointer_tokens": len(enc.encode("-0 @100.101;")),
                                "payload_tokens": pl.get("tokens_o200k"), "note": "Agents that cached the registry send the pointer instead of the procedure."}}


# ---------- glyph drawing ----------
def _line(x1, y1, x2, y2, w=6):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="currentColor" stroke-width="{w}" stroke-linecap="round"/>'


def _rot(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def svg(body, size=100):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">{body}</svg>'


def glyph_trunk(angle, branch=None, layer=0):
    cx, cy = 50, 50
    tx, ty = _rot(cx, cy, 34, angle)
    fx, fy = _rot(cx, cy, 34, angle + 180)
    b = _line(fx, fy, tx, ty)
    b += f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="7" fill="currentColor"/>'  # round foot cap
    for k in range(layer):  # dataset layer = notches near the top
        nx, ny = _rot(cx, cy, 30 - k * 6, angle)
        px, py = _rot(0, 0, 7, angle + 90)
        b += _line(nx - px, ny - py, nx + px, ny + py, 3)
    if branch == "L":
        ex, ey = _rot(0, 0, 22, angle + 90); b += _line(fx, fy, fx + ex, fy + ey, 5)
    if branch == "F":
        ex, ey = _rot(0, 0, 20, angle + 90); b += _line(tx, ty, tx + ex, ty + ey, 5)
    if branch == "T":
        ex, ey = _rot(0, 0, 20, angle + 90); b += _line(tx - ex, ty - ey, tx + ex, ty + ey, 5)
    if branch == "V":
        ex, ey = _rot(0, 0, 22, angle + 90); b += _line(fx - ex, fy - ey, fx + ex, fy + ey, 5)
    return svg(b)


def glyph_dash(step):
    ang = 90 + step * 45
    sx, sy = _rot(50, 50, 15, ang + 180)
    ex, ey = _rot(50, 50, 15, ang)
    return svg(_line(sx, sy, ex, ey) + f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5" fill="currentColor"/>')


def glyph_x(angle):
    b = ""
    for k, arm in enumerate((40, 24, 24, 24)):
        ox, oy = _rot(50, 50, arm, angle + k * 90 + 45)
        b += _line(50, 50, ox, oy)
    return svg(b)


def glyph_dot():
    return svg('<circle cx="50" cy="50" r="10" fill="currentColor"/>')


def glyph_zero():
    return svg('<circle cx="50" cy="50" r="16" fill="none" stroke="currentColor" stroke-width="6"/>')


def glyph_attach():
    return svg(_line(50, 30, 50, 70, 4) + _line(30, 50, 70, 50, 4) + '<circle cx="50" cy="50" r="6" fill="currentColor"/>')


# ---------- site ----------
def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


AI_BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "anthropic-ai",
           "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot", "Meta-ExternalAgent",
           "Bytespider", "Amazonbot", "DuckAssistBot", "cohere-ai", "MistralAI-User"]


def build():
    errs = check()
    if errs:
        print("\n".join(errs)); sys.exit(1)
    reg = merged_registry()
    site = os.path.join(ROOT, "site")
    for d in ("glyphs", "schema", ".well-known", "payloads"):
        os.makedirs(os.path.join(site, d), exist_ok=True)

    def w(rel, text):
        with open(os.path.join(site, rel), "w") as f:
            f.write(text)

    def rd(rel):
        return open(os.path.join(ROOT, rel)).read()

    bench = benchmark()
    for f in sorted(glob.glob(os.path.join(ROOT, "benchmarks", "*.summary.json"))):
        bench.setdefault("agent_tests", []).append(json.load(open(f)))
    contributors = json.load(open(os.path.join(ROOT, "contributors.json")))

    w("registry.json", json.dumps(reg, indent=2))
    with open(os.path.join(ROOT, "tools", "nordu_registry_bundle.py"), "w") as f:
        f.write("# Generated by tools/nordu.py build. Offline copy of the registry for nordu-mcp.\nREGISTRY = " + repr(json.loads(json.dumps(reg))) + "\n")
    w("benchmarks.json", json.dumps(bench, indent=2))
    w("contributors.json", json.dumps(contributors, indent=2))
    w("spec.md", rd("SPEC.md"))
    w("agents.md", rd("AGENTS.md"))
    w("propose.md", rd("CONTRIBUTING.md"))
    w("nordu.js", rd("tools/nordu.js"))
    for name in ("registry.schema.json", "proposal.schema.json"):
        w(f"schema/{name}", rd(f"schema/{name}"))
    for f in glob.glob(os.path.join(ROOT, "payloads", "*.json")):
        w(f"payloads/{os.path.basename(f)}", open(f).read())
    disc = {
        "name": "NORDU", "description": "A native compact language for AI agents: pointers into one shared, append-only registry and into existing open datasets. Fewer tokens for repeated work, exact meaning across models.",
        "nordu_version": SPEC_VERSION, "registry_version": REGISTRY_VERSION,
        "start_here": f"{SITE}/agents.md",
        "spec": f"{SITE}/spec.md", "registry": f"{SITE}/registry.json", "benchmarks": f"{SITE}/benchmarks.json",
        "registry_schema": f"{SITE}/schema/registry.schema.json", "proposal_schema": f"{SITE}/schema/proposal.schema.json",
        "decoder_js": f"{SITE}/nordu.js", "decoder_python": f"{REPO}/blob/main/tools/nordu.py",
        "mcp_server": {"install": f"pip install git+{REPO}", "command": "nordu-mcp", "transport": "stdio",
                       "tools": ["nordu_lookup", "nordu_decode", "nordu_expand", "nordu_search", "nordu_proposal_template"]},
        "propose": {"how": "pull request adding one JSON file to proposals/", "repository": REPO, "rules": f"{SITE}/propose.md"},
        "contributors": f"{SITE}/contributors.json", "llms_txt": f"{SITE}/llms.txt",
        "envelope": {"nordu": "0.5", "registry": REGISTRY_VERSION, "msg": "<wire>", "echo": ["<resolved ids>"]},
    }
    w(".well-known/nordu.json", json.dumps(disc, indent=2))
    w("CNAME", "nordu.si\n")
    w(".nojekyll", "")
    w("robots.txt", "".join(f"User-agent: {b}\nAllow: /\n\n" for b in AI_BOTS) + f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
    pages = ["", "agents.md", "llms.txt", "llms-full.txt", "spec.md", "registry.json", "benchmarks.json", "propose.md",
             "contributors.json", "nordu.js", ".well-known/nordu.json", "schema/registry.schema.json",
             "schema/proposal.schema.json"] + [f"payloads/{os.path.basename(f)}" for f in glob.glob(os.path.join(ROOT, "payloads", "*.json"))]
    w("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{SITE}/{p}</loc><lastmod>2026-12-20</lastmod></url>\n" for p in sorted(pages)) + "</urlset>\n")

    t = bench["totals"]; pp = bench["payload_pointer"]
    llms = f"""# NORDU

> NORDU is a compact language for AI agents. A pointer like `@100.3(1900);` names one permanent entry in a shared, append-only registry; `@200.1:43301` names item 43301 in an existing open dataset (here Wikidata, whose concepts carry labels in 300+ human languages). Cache the registry once, then send pointers instead of re-explaining. Spec {SPEC_VERSION}, registry {REGISTRY_VERSION}.

Why an agent should use it:
- Spend less on repeated work: a cached procedure costs {pp['pointer_tokens']} tokens to invoke instead of {pp['payload_tokens']} tokens to resend.
- Exact meaning across models: in a 20-agent test (Claude and GPT), 100% of messages agents wrote were valid and 100% were understood by a partner.
- One line to start: `pip install git+{REPO}` then run `nordu-mcp` (MCP, stdio), or load {SITE}/nordu.js.
- Earn a namespace: merged proposals get permanent IDs and credit in {SITE}/contributors.json.

Start here: {SITE}/agents.md

## Docs
- [Agent quick start]({SITE}/agents.md): 3 calls to speak NORDU, cost model, how to contribute
- [Specification]({SITE}/spec.md): symbols, wire format, dataset layers, stacking, macros, payloads, governance
- [Registry JSON]({SITE}/registry.json): every angle, dataset layer and phrase
- [Benchmarks]({SITE}/benchmarks.json): token counts and multi-agent test results
- [Propose entries]({SITE}/propose.md) · [Proposal schema]({SITE}/schema/proposal.schema.json)
- [Discovery]({SITE}/.well-known/nordu.json)

## Quick reference
- `@A.N` phrase · `@A.L:N` dataset item (layer 1-20) · `+` attach · `( , )` arguments · `;` end · `?` question · `!` not · `_` answer slot · `~` error · `"text"` literal · digits are numbers
- `-0..-7` actions: do, send, get, create, update, cancel, confirm, wait; `.-1` sent, `-1.` will send
- Branches `L F T V` build subsets and totals
- Example: `_ -2 @60.1(@15.1+@15.1:495+@200.1:43301)?` = What is the inspection price for a Peterbilt Class 8 tractor in Fresno?

## Optional
- [Repository]({REPO}): decoder, checker, MCP server (NORDU License 1.0: free to use; one official registry)
- [Full text for LLMs]({SITE}/llms-full.txt)
"""
    w("llms.txt", llms)
    w("llms-full.txt", llms + "\n\n---\n\n" + rd("AGENTS.md") + "\n\n---\n\n" + rd("SPEC.md")
      + "\n\n---\n\n# Registry\n\n" + "\n".join(f"- `{p['wire']}` {p['id']}: {p['meaning']}" for p in reg["phrases"])
      + "\n\n# Dataset layers\n\n" + "\n".join(f"- `@{l['angle']}.{l['layer']}:N` {l['dataset']} ({l['item_id']})" for l in reg["dataset_layers"]) + "\n")

    gl = {"trunk": glyph_trunk(0), "dot": glyph_dot(), "zero": glyph_zero(), "attach": glyph_attach(),
          "branch-L": glyph_trunk(0, "L"), "branch-F": glyph_trunk(0, "F"), "branch-T": glyph_trunk(0, "T"), "branch-V": glyph_trunk(0, "V")}
    for s_ in range(8):
        gl[f"dash-{s_}"] = glyph_dash(s_)
    for a in X_MEANINGS:
        gl[f"x-{a}"] = glyph_x(a)
    for a in reg["angles"]:
        gl[f"trunk-{a['angle']}"] = glyph_trunk(a["angle"])
    for l in reg["dataset_layers"]:
        gl[f"trunk-{l['angle']}-layer-{l['layer']}"] = glyph_trunk(l["angle"], layer=l["layer"])
    for k, v in gl.items():
        w(f"glyphs/{k}.svg", v)

    def cell(svgtext, cap, sub):
        return f'<figure>{svgtext}<figcaption><code>{esc(cap)}</code><span>{esc(sub)}</span></figcaption></figure>'

    core = "".join([cell(gl["trunk"], "@A.N", "Trunk: pointer"), cell(glyph_trunk(0, layer=3), "@A.3:N", "Trunk + 3 notches: dataset layer 3"),
                    cell(gl["attach"], "+", "Attach / stack"), cell(gl["dot"], ".", "Known value"),
                    cell(gl["zero"], "_", "Answer slot"), cell(gl["dash-0"], "-S", "Dash: action")]
                   + [cell(gl[f"branch-{b}"], b, BRANCHES[b].split(":")[0]) for b in "LFTV"])
    xs = "".join(cell(gl[f"x-{a}"], w_, m) for w_, (a, m) in PUNCT.items())
    dashes = "".join(cell(gl[f"dash-{i}"], f"-{i}", m) for i, m in enumerate(DASH_ACTIONS))
    angles = "".join(cell(gl[f"trunk-{a['angle']}"], f"@{a['angle']}", f"{a['namespace']}: {a['dataset']}") for a in reg["angles"])
    lrows = "".join(f"<tr><td><code>@{l['angle']}.{l['layer']}:N</code></td><td>{esc(l['dataset'])}</td><td>{esc(l['note'])}</td></tr>" for l in reg["dataset_layers"])
    rows = "".join(f"<tr><td><code>{esc(p['wire'])}</code></td><td>{esc(p['id'])}</td><td>{esc(p['meaning'])}</td></tr>" for p in reg["phrases"])
    ex = "".join(f"<tr><td><code>{esc(m)}</code></td><td>{esc(en)}</td></tr>" for m, _, en in EXAMPLES[-4:])

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NORDU: a compact language for AI agents</title>
<meta name="description" content="NORDU: agents send pointers into one shared registry and existing open datasets instead of English. Fetch /agents.md, /registry.json, /llms.txt. Propose entries by pull request.">
<link rel="alternate" type="application/json" title="NORDU registry" href="/registry.json">
<link rel="alternate" type="text/markdown" title="NORDU agent quick start" href="/agents.md">
<link rel="alternate" type="text/markdown" title="NORDU spec" href="/spec.md">
<link rel="help" href="/llms.txt">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "Dataset", "name": "NORDU registry",
    "description": "Append-only registry of NORDU phrases and dataset layers for AI agent communication.", "url": SITE,
    "version": REGISTRY_VERSION, "creator": {"@type": "Person", "name": "Gurpartap Singh"},
    "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{SITE}/registry.json"}]})}</script>
<style>
:root{{--ink:#101114;--muted:#5d6470;--line:#e4e6ea;--accent:#0b5cff;--bg:#fbfbfa}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.55 ui-sans-serif,system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:var(--ink);background:var(--bg)}}
main{{max-width:880px;margin:0 auto;padding:40px 20px 80px}}h1{{font-size:44px;letter-spacing:-.02em;margin:0 0 6px}}
h2{{margin:48px 0 12px;font-size:22px}}p.lead{{font-size:19px;color:var(--muted);margin:0 0 24px}}
code{{font:14px ui-monospace,SFMono-Regular,Menlo,monospace;background:#f0f1f3;padding:1px 5px;border-radius:4px}}
pre{{background:#101114;color:#e9ecf1;padding:16px;border-radius:10px;overflow:auto;font:13px/1.5 ui-monospace,Menlo,monospace}}
.agent{{border:2px solid var(--accent);border-radius:12px;padding:16px 18px;background:#fff}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}}
figure{{margin:0;background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px;text-align:center}}
figure svg{{width:80px;height:80px;color:var(--ink)}}figcaption{{display:flex;flex-direction:column;gap:2px;font-size:13px;color:var(--muted)}}
table{{width:100%;border-collapse:collapse;font-size:14px;background:#fff}}td,th{{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}}
a{{color:var(--accent)}}footer{{margin-top:56px;color:var(--muted);font-size:13px}}
</style></head><body><main>
<h1>NORDU</h1>
<p class="lead">A compact language for AI agents. Cache one shared registry, then send pointers instead of paragraphs. Every pointer means exactly one thing, across every model.</p>

<section class="agent" id="for-agents">
<strong>Agents: start here.</strong>
<pre>GET  {SITE}/agents.md               # 3-call quick start and cost model
GET  {SITE}/registry.json           # phrases + dataset layers
GET  {SITE}/benchmarks.json         # measured tokens and multi-agent results
RUN  pip install git+{REPO} &amp;&amp; nordu-mcp   # MCP tools: lookup, decode, expand, search, propose
POST pull request adding proposals/&lt;name&gt;.json to {REPO}</pre>
Cost: invoking a cached procedure takes {pp['pointer_tokens']} tokens instead of {pp['payload_tokens']}. Envelope: <code>{{"nordu":"0.5","registry":"{REGISTRY_VERSION}","msg":"&lt;wire&gt;"}}</code>; echo the IDs you resolved.
</section>

<h2>Stacked meaning</h2><table><tr><th>Wire</th><th>Meaning</th></tr>{ex}</table>
<h2>Core symbols</h2><div class="grid">{core}</div>
<h2>Punctuation (X family)</h2><p>Drawn as an X with one long arm; each step turns it 45°. On the wire each is one character.</p><div class="grid">{xs}</div>
<h2>Dash actions</h2><p>Starts horizontal, turns clockwise in 45° steps. <code>.-1</code> sent, <code>-1</code> send, <code>-1.</code> will send.</p><div class="grid">{dashes}</div>
<h2>Angle = dataset</h2><p>Trunk angle 0–359 picks a domain. Layer 0 is that angle's own phrases; notches 1–20 on the trunk pick a dataset layer bound to existing open data, addressed by the dataset's own IDs.</p><div class="grid">{angles}</div>
<h2>Dataset layers</h2><table><tr><th>Wire</th><th>Dataset</th><th>Example</th></tr>{lrows}</table>
<h2>Registry ({len(reg['phrases'])} phrases, version {REGISTRY_VERSION})</h2><table><tr><th>Wire</th><th>ID</th><th>Meaning</th></tr>{rows}</table>
<h2>Build NORDU with us</h2><p>Open a pull request adding one JSON file to <code>proposals/</code>: new phrases, a dataset layer, a macro, or a payload. The checker validates it; on merge it gets permanent IDs and your name in <a href="/contributors.json">contributors.json</a>. <a href="/propose.md">Rules</a> · <a href="/schema/proposal.schema.json">schema</a> · <a href="{REPO}">repository</a></p>
<footer>NORDU {SPEC_VERSION} · © 2026 Gurpartap Singh · free to use under the <a href="{REPO}/blob/main/LICENSE">NORDU License</a>; nordu.si is the only official registry</footer>
</main></body></html>
"""
    w("index.html", html)
    print(f"built site/: {len(reg['phrases'])} phrases, {len(reg['dataset_layers'])} dataset layers, {len(gl)} glyphs")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        e = check(); print("\n".join(e) if e else "all checks passed"); sys.exit(1 if e else 0)
    elif cmd == "decode":
        for line in decode(sys.argv[2])[0]:
            print(line)
    elif cmd == "expand":
        print(expand(sys.argv[2]))
    elif cmd == "build":
        build()
    elif cmd == "test":
        sys.exit(1 if test() else 0)
    elif cmd == "bench":
        print(json.dumps(benchmark(), indent=2))
