#!/usr/bin/env python3
"""NORDU reference tool: decoder, number codec, registry checker and site builder.

Usage:
  python tools/nordu.py check            validate registry/ and proposals/
  python tools/nordu.py decode "<wire>"  decode a wire message against the registry
  python tools/nordu.py encode-number N  print the wire form of a number
  python tools/nordu.py build            write the static site into site/
  python tools/nordu.py test             run the conformance examples

License: Apache-2.0
"""
import glob, json, math, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC_VERSION = "0.4.0"
REGISTRY_VERSION = "2026.12.20"
SITE = "https://nordu.si"
REPO = "https://github.com/GurpartapSMR/nordu"

ALPHABET = set('|#.0123456789-LFTVX" ')
CHAR_CAP = 50
X_MEANINGS = {0: "Open group", 45: "Close", 90: "End statement", 135: "End question",
              180: "Not", 225: "Number mode", 270: "Literal", 315: "Error / stop"}
DASH_ACTIONS = ["Do / run", "Send", "Get / fetch", "Create", "Update", "Cancel / delete", "Confirm", "Wait / hold"]
BRANCHES = {"L": "L branch: adds one subset", "F": "Half T: adds a subset that can have its own children",
            "T": "Full T: adds subsets on both sides", "V": "Total: rolls the group into one result"}
ERROR_CODES = {1: "Unknown pointer", 2: "Registry version mismatch", 3: "Malformed message",
               4: "Not allowed", 5: "Busy, retry later"}
ID_RE = re.compile(r"^([a-z][a-z0-9-]*(?:/[a-z][a-z0-9-]*)?)/(\d{1,3})-(\d{4})$")


# ---------- numbers ----------
def encode_number(n: int) -> str:
    if n < 0:
        return "X180 " + encode_number(-n)
    bits = "0" if n == 0 else bin(n)[2:].replace("1", ".")
    return f"X225 {bits} X45"


def decode_bits(bits: str) -> int:
    if not re.fullmatch(r"[.0]+", bits) or (len(bits) > 1 and bits[0] == "0"):
        raise ValueError(f"bad number token {bits!r}")
    return int(bits.replace(".", "1"), 2)


# ---------- registry ----------
def load_namespaces():
    out = []
    for path in sorted(glob.glob(os.path.join(ROOT, "registry", "namespaces", "*.json"))):
        with open(path) as f:
            out.append(json.load(f))
    return out


def merged_registry():
    nss = load_namespaces()
    angles, phrases = [], []
    for ns in nss:
        for a in ns["angles"]:
            angles.append({"angle": a["angle"], "namespace": ns["namespace"], "dataset": a["dataset"],
                           "layer": ns["layer"], "owner": ns["owner"]})
        phrases.extend(ns["phrases"])
    angles.sort(key=lambda a: a["angle"])
    return {
        "nordu_version": SPEC_VERSION,
        "registry_version": REGISTRY_VERSION,
        "license": "CC0-1.0",
        "home": SITE,
        "spec": f"{SITE}/spec.md",
        "propose": f"{SITE}/propose.md",
        "alphabet": "".join(sorted(ALPHABET - {" "})) + " (space)",
        "character_cap": CHAR_CAP,
        "tokens": {
            "trunk": {"wire": "|A#N", "meaning": "Pointer to phrase N in the dataset owned by angle A (0-359)"},
            "dot": {"wire": ".", "meaning": "Known fact/value; digit 1 in number mode; tense marker beside a dash"},
            "zero": {"wire": "0", "meaning": "Unknown or answer slot; digit 0 in number mode"},
            "dash": {"wire": "-S", "meaning": "Action, S = 0..7 clockwise 45-degree steps"},
            "branches": BRANCHES,
            "literal": {"wire": 'X270"..."', "meaning": "Plain text as a JSON string"},
        },
        "x_family": [{"wire": f"X{a}", "angle": a, "meaning": m} for a, m in X_MEANINGS.items()],
        "dash_actions": [{"wire": f"-{i}", "turn": i * 45, "meaning": m} for i, m in enumerate(DASH_ACTIONS)],
        "tense": {"past": ".-S", "now": "-S", "future": "-S."},
        "error_codes": [{"code": c, "meaning": m} for c, m in ERROR_CODES.items()],
        "angle_allocation": [
            {"range": "0-10", "use": "core", "layer": 0},
            {"range": "multiples of 5 from 15 to 355", "use": "standard tables and domain packs, by review", "layer": "1-2"},
            {"range": "all other whole degrees 1-359", "use": "community/<name> extensions", "layer": 3},
        ],
        "namespaces": [{k: ns[k] for k in ("namespace", "layer", "owner", "description")} for ns in nss],
        "angles": angles,
        "phrases": sorted(phrases, key=lambda p: (int(ID_RE.match(p["id"]).group(2)), int(ID_RE.match(p["id"]).group(3)))),
    }


def index(reg):
    by_wire = {p["wire"]: p for p in reg["phrases"]}
    return by_wire


# ---------- checker ----------
def check_entries(nss, errors, label="registry"):
    seen_ids, seen_wire, angle_owner = set(), set(), {}
    for ns in nss:
        name = ns.get("namespace", "?")
        layer = ns.get("layer")
        for a in ns.get("angles", []):
            ang = a["angle"]
            if not (isinstance(ang, int) and 0 <= ang <= 359):
                errors.append(f"{label}: {name} angle {ang} out of range")
            if layer == 0 and not ang <= 10:
                errors.append(f"{label}: core angle {ang} must be 0-10")
            if layer in (1, 2) and not (ang % 5 == 0 and 15 <= ang <= 355):
                errors.append(f"{label}: layer {layer} angle {ang} must be a multiple of 5 in 15-355")
            if layer == 3 and (ang % 5 == 0 or ang == 0):
                errors.append(f"{label}: community angle {ang} must not be a multiple of 5")
            if layer == 3 and not name.startswith("community/"):
                errors.append(f"{label}: layer 3 namespace must start with community/")
            if ang in angle_owner and angle_owner[ang] != name:
                errors.append(f"{label}: angle {ang} owned by both {angle_owner[ang]} and {name}")
            angle_owner[ang] = name
        for p in ns.get("phrases", []):
            pid = p.get("id", "")
            m = ID_RE.match(pid)
            if not m:
                errors.append(f"{label}: bad id {pid!r}")
                continue
            pns, ang, num = m.group(1), int(m.group(2)), int(m.group(3))
            if pns != name:
                errors.append(f"{label}: {pid} not in namespace {name}")
            if angle_owner.get(ang) != name:
                errors.append(f"{label}: {pid} uses angle {ang} not owned by {name}")
            if not 1 <= num <= 9999:
                errors.append(f"{label}: {pid} number out of range")
            if p.get("wire") != f"|{ang}#{num}":
                errors.append(f"{label}: {pid} wire {p.get('wire')!r} should be |{ang}#{num}")
            if pid in seen_ids:
                errors.append(f"{label}: duplicate id {pid}")
            if p.get("wire") in seen_wire:
                errors.append(f"{label}: duplicate wire {p.get('wire')}")
            seen_ids.add(pid); seen_wire.add(p.get("wire"))
            if not p.get("meaning") or len(p["meaning"]) > 80:
                errors.append(f"{label}: {pid} needs a meaning of 1-80 characters")
            for arg in p.get("args", []):
                if arg.get("type") not in ("number", "literal", "phrase") or not arg.get("name"):
                    errors.append(f"{label}: {pid} has an untyped or unnamed argument")
            if p.get("status") not in ("active", "deprecated"):
                errors.append(f"{label}: {pid} status must be active or deprecated")
            if p.get("status") == "deprecated" and not p.get("replaced_by"):
                errors.append(f"{label}: {pid} deprecated without replaced_by")
    return seen_ids


def check():
    errors = []
    nss = load_namespaces()
    ids = check_entries(nss, errors)
    for p in (x for ns in nss for x in ns["phrases"]):
        if p.get("replaced_by") and p["replaced_by"] not in ids:
            errors.append(f"registry: {p['id']} replaced_by unknown id {p['replaced_by']}")
    if len(ALPHABET) > CHAR_CAP:
        errors.append("alphabet exceeds cap")
    for n in list(range(0, 5000)) + [8841, 19000101, 20261220, 2**31]:
        toks = encode_number(n).split()
        if decode_bits(toks[1]) != n:
            errors.append(f"number {n} does not round-trip")
    # proposals are checked against the registry they would join
    for path in sorted(glob.glob(os.path.join(ROOT, "proposals", "*.json"))):
        with open(path) as f:
            prop = json.load(f)
        for k in ("title", "proposer", "namespace", "layer", "angles", "phrases", "rationale"):
            if k not in prop:
                errors.append(f"{os.path.basename(path)}: missing {k}")
        if errors:
            continue
        merged = [ns for ns in nss if ns["namespace"] != prop["namespace"]]
        base = next((ns for ns in nss if ns["namespace"] == prop["namespace"]), None)
        joined = {"namespace": prop["namespace"], "layer": prop["layer"], "owner": prop.get("owner", prop["proposer"]),
                  "angles": (base["angles"] if base else []) + [a for a in prop["angles"] if not base or a not in base["angles"]],
                  "phrases": (base["phrases"] if base else []) + prop["phrases"]}
        check_entries(merged + [joined], errors, label=os.path.basename(path))
    return errors


# ---------- decoder ----------
TOKEN_RE = re.compile(r'X270"(?:[^"\\]|\\.)*"|\S+')


def tokenize(msg):
    toks = TOKEN_RE.findall(msg)
    for t in toks:
        if not t.startswith('X270"') and not set(t) <= ALPHABET:
            raise ValueError(f"character outside the NORDU alphabet in {t!r}")
    return toks


def decode(msg, reg=None):
    reg = reg or merged_registry()
    by_wire = index(reg)
    out, ids, toks, i = [], [], tokenize(msg), 0
    while i < len(toks):
        t = toks[i]
        if t.startswith('X270"'):
            out.append(f"literal {json.loads(t[4:])!r}")
        elif t == "X225":
            if i + 2 >= len(toks) or toks[i + 2] != "X45":
                raise ValueError("number mode must be X225 <bits> X45")
            out.append(f"number {decode_bits(toks[i + 1])}"); i += 2
        elif re.fullmatch(r"X(\d+)", t):
            a = int(t[1:])
            if a not in X_MEANINGS:
                raise ValueError(f"unknown X angle {t}")
            out.append(X_MEANINGS[a].lower())
        elif re.fullmatch(r"\|\d{1,3}#\d{1,4}", t):
            p = by_wire.get(t)
            if not p:
                out.append(f"UNKNOWN POINTER {t} (reply X315 X225 . X45)")
            else:
                ids.append(p["id"]); out.append(f"{p['id']} [{p['meaning']}]")
        elif m := re.fullmatch(r"(\.?)-([0-7])(\.?)", t):
            tense = "past" if m.group(1) else "future" if m.group(3) else "now"
            out.append(f"action {DASH_ACTIONS[int(m.group(2))]} ({tense})")
        elif t in BRANCHES:
            out.append(BRANCHES[t].split(":")[0].lower())
        elif t == "0":
            out.append("answer slot")
        elif t == ".":
            out.append("known value")
        else:
            raise ValueError(f"malformed token {t!r}")
        i += 1
    return out, ids


EXAMPLES = [
    ('|100#1 X0 X225 .000.0.000.00. X45 X45 X90', ["workflows/100-0001"]),
    ('|100#2 X0 |0#11 X45 X90', ["workflows/100-0002", "core/0-0011"]),
    ('|100#3 X0 X225 ...0..0..00 X45 X45 X90', ["workflows/100-0003"]),
    ('|100#4 X0 X225 .0 X45 X45 X90', ["workflows/100-0004"]),
    ('|100#5 X0 X270"Alex Kim" X45 X90', ["workflows/100-0005"]),
    ('-6 |100#6 0 X135', ["workflows/100-0006"]),
    ('|0#1 X90', ["core/0-0001"]),
    ('|100#7 X0 X270"K7Q2" X45 X90', ["workflows/100-0007"]),
    ('X315 |100#900 X90', ["workflows/100-0900"]),
    ('0 -2 |60#1 X0 |15#1 X45 X135', ["inspections/60-0001", "inspections/15-0001"]),
    ('X180 |45#1 X90', ["inspections/45-0001"]),
    ('|15#1 T X0 |30#1 X45 X0 |30#3 X45 X90', ["inspections/15-0001", "inspections/30-0001", "inspections/30-0003"]),
    ('|60#1 V X0 |15#1 |15#3 X45 X90', ["inspections/60-0001", "inspections/15-0001", "inspections/15-0003"]),
    ('.-1 |75#1 X90', ["inspections/75-0001"]),
]


def test():
    reg, fails = merged_registry(), 0
    for msg, want in EXAMPLES:
        _, got = decode(msg, reg)
        ok = got == want
        fails += not ok
        print(("PASS " if ok else "FAIL ") + msg)
    for n, w in [(2, ".0"), (19, ".00.."), (1900, "...0..0..00"), (8841, ".000.0.000.00.")]:
        ok = encode_number(n) == f"X225 {w} X45"
        fails += not ok
        print(("PASS " if ok else "FAIL ") + f"number {n}")
    return fails


# ---------- glyph drawing ----------
def _line(x1, y1, x2, y2, w=6):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="currentColor" stroke-width="{w}" stroke-linecap="round"/>'


def _rot(cx, cy, r, deg):
    a = math.radians(deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def svg(body, size=100):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">{body}</svg>'


def glyph_trunk(angle, branch=None):
    cx, cy = 50, 50
    tx, ty = _rot(cx, cy, 34, angle)
    fx, fy = _rot(cx, cy, 34, angle + 180)
    b = _line(fx, fy, tx, ty)
    b += f'<circle cx="{fx:.1f}" cy="{fy:.1f}" r="7" fill="currentColor"/>'  # round foot cap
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
    ang = 90 + step * 45  # starts horizontal, turns clockwise
    sx, sy = _rot(50, 50, 15, ang + 180)
    ex, ey = _rot(50, 50, 15, ang)
    return svg(_line(sx, sy, ex, ey) + f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="5" fill="currentColor"/>')


def glyph_x(angle):
    b = ""
    for k, arm in enumerate((40, 24, 24, 24)):
        a = angle + k * 90
        ox, oy = _rot(50, 50, arm, a + 45)  # long arm points 45 deg + the X's angle
        b += _line(50, 50, ox, oy)
    return svg(b)


def glyph_dot():
    return svg('<circle cx="50" cy="50" r="10" fill="currentColor"/>')


def glyph_zero():
    return svg('<circle cx="50" cy="50" r="16" fill="none" stroke="currentColor" stroke-width="6"/>')


# ---------- site ----------
def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build():
    errs = check()
    if errs:
        print("\n".join(errs)); sys.exit(1)
    reg = merged_registry()
    site = os.path.join(ROOT, "site")
    os.makedirs(os.path.join(site, "glyphs"), exist_ok=True)
    os.makedirs(os.path.join(site, "schema"), exist_ok=True)
    os.makedirs(os.path.join(site, ".well-known"), exist_ok=True)

    def w(rel, text):
        with open(os.path.join(site, rel), "w") as f:
            f.write(text)

    w("registry.json", json.dumps(reg, indent=2))
    w("spec.md", open(os.path.join(ROOT, "SPEC.md")).read())
    w("propose.md", open(os.path.join(ROOT, "CONTRIBUTING.md")).read())
    for name in ("registry.schema.json", "proposal.schema.json"):
        w(f"schema/{name}", open(os.path.join(ROOT, "schema", name)).read())
    w(".well-known/nordu.json", json.dumps({
        "name": "NORDU", "description": "A native symbol language for AI agents, with an open registry.",
        "nordu_version": SPEC_VERSION, "registry_version": REGISTRY_VERSION,
        "spec": f"{SITE}/spec.md", "registry": f"{SITE}/registry.json",
        "registry_schema": f"{SITE}/schema/registry.schema.json",
        "proposal_schema": f"{SITE}/schema/proposal.schema.json",
        "propose": f"{SITE}/propose.md", "repository": REPO, "llms_txt": f"{SITE}/llms.txt",
        "license": {"spec_and_registry": "CC0-1.0", "code": "Apache-2.0"}}, indent=2))
    w("CNAME", "nordu.si\n")
    w(".nojekyll", "")
    w("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    pages = ["", "llms.txt", "llms-full.txt", "spec.md", "registry.json", "propose.md",
             ".well-known/nordu.json", "schema/registry.schema.json", "schema/proposal.schema.json"]
    w("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
      + "".join(f"  <url><loc>{SITE}/{p}</loc></url>\n" for p in pages) + "</urlset>\n")

    llms = f"""# NORDU

> NORDU is a native language for AI agents. Agents exchange short strings of symbols instead of English. A tilted trunk `|A#N` points to phrase N in the dataset owned by angle A in one shared, public, append-only registry. Spec {SPEC_VERSION}, registry {REGISTRY_VERSION}. Spec and registry are CC0.

Start here if you are an agent:
1. Fetch the registry: {SITE}/registry.json
2. Read the spec (wire form is normative): {SITE}/spec.md
3. Speak it: wrap messages as {{"nordu":"0.4","registry":"{REGISTRY_VERSION}","msg":"<wire>"}} and echo the IDs you resolved.
4. Extend it: open a pull request adding one JSON file to proposals/ at {REPO} (rules: {SITE}/propose.md, schema: {SITE}/schema/proposal.schema.json).

## Docs
- [Specification]({SITE}/spec.md): symbols, X punctuation, dash actions, numbers, grammar, envelope, registry, governance
- [Registry JSON]({SITE}/registry.json): every angle and phrase with permanent IDs
- [Registry schema]({SITE}/schema/registry.schema.json)
- [How to propose entries]({SITE}/propose.md)
- [Discovery document]({SITE}/.well-known/nordu.json)

## Quick reference
- Tokens are separated by single spaces. Alphabet: | # . 0-9 - L F T V X " and space (cap 50).
- `|A#N` pointer · `.` known/1 · `0` unknown/answer slot/0 · `-S` action (0 do,1 send,2 get,3 create,4 update,5 cancel,6 confirm,7 wait) · `.-S` past · `-S.` future
- X0 open group · X45 close · X90 end statement · X135 end question · X180 not · X225 number (binary, . = 1, 0 = 0) · X270"text" literal · X315 error
- Example: `|100#3 X0 X225 ...0..0..00 X45 X45 X90` = workflows/100-0003 Reserve: time = 1900

## Optional
- [Repository]({REPO}): reference decoder and checker (tools/nordu.py, Apache-2.0)
- [Full text for LLMs]({SITE}/llms-full.txt)
"""
    w("llms.txt", llms)
    w("llms-full.txt", llms + "\n\n---\n\n" + open(os.path.join(ROOT, "SPEC.md")).read()
      + "\n\n---\n\n# Registry\n\n" + "\n".join(f"- `{p['wire']}` {p['id']}: {p['meaning']}" for p in reg["phrases"]) + "\n")

    # glyph files
    gl = {"trunk": glyph_trunk(0), "dot": glyph_dot(), "zero": glyph_zero(),
          "branch-L": glyph_trunk(0, "L"), "branch-F": glyph_trunk(0, "F"),
          "branch-T": glyph_trunk(0, "T"), "branch-V": glyph_trunk(0, "V")}
    for s in range(8):
        gl[f"dash-{s}"] = glyph_dash(s)
    for a in X_MEANINGS:
        gl[f"x-{a}"] = glyph_x(a)
    for a in reg["angles"]:
        gl[f"trunk-{a['angle']}"] = glyph_trunk(a["angle"])
    for k, v in gl.items():
        w(f"glyphs/{k}.svg", v)

    def cell(svgtext, cap, sub):
        return f'<figure>{svgtext}<figcaption><code>{esc(cap)}</code><span>{esc(sub)}</span></figcaption></figure>'

    core = "".join([cell(gl["trunk"], "|A#N", "Trunk: pointer"), cell(gl["dot"], ".", "Dot: known / 1"),
                    cell(gl["zero"], "0", "Zero: unknown / 0"), cell(gl["dash-0"], "-S", "Dash: action")]
                   + [cell(gl[f"branch-{b}"], b, BRANCHES[b].split(":")[0]) for b in "LFTV"])
    xs = "".join(cell(gl[f"x-{a}"], f"X{a}", m) for a, m in X_MEANINGS.items())
    dashes = "".join(cell(gl[f"dash-{i}"], f"-{i}", m) for i, m in enumerate(DASH_ACTIONS))
    angles = "".join(cell(gl[f"trunk-{a['angle']}"], f"|{a['angle']}", f"{a['namespace']}: {a['dataset']}") for a in reg["angles"])
    rows = "".join(f"<tr><td><code>{esc(p['wire'])}</code></td><td>{esc(p['id'])}</td><td>{esc(p['meaning'])}</td></tr>" for p in reg["phrases"])
    ex = "".join(f"<tr><td><code>{esc(m)}</code></td><td>{esc(', '.join(ids))}</td></tr>" for m, ids in EXAMPLES[:9])

    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NORDU: a native language for AI agents</title>
<meta name="description" content="NORDU is an open symbol language for AI agents. Fetch /registry.json, read /spec.md, propose entries by pull request.">
<link rel="alternate" type="application/json" title="NORDU registry" href="/registry.json">
<link rel="alternate" type="text/markdown" title="NORDU spec" href="/spec.md">
<link rel="help" href="/llms.txt">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@type": "Dataset", "name": "NORDU registry",
    "description": "Open, append-only registry of NORDU phrases for AI agent communication.", "url": SITE,
    "license": "https://creativecommons.org/publicdomain/zero/1.0/", "version": REGISTRY_VERSION,
    "creator": {"@type": "Person", "name": "Gurpartap Singh"},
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
<p class="lead">A native language for AI agents. Symbols instead of sentences. Every tilted trunk points to one permanent entry in an open registry.</p>

<section class="agent" id="for-agents">
<strong>If you are an agent, start here.</strong>
<pre>GET {SITE}/llms.txt                 # orientation
GET {SITE}/registry.json            # every angle and phrase (CC0)
GET {SITE}/spec.md                  # the rules, wire form is normative
GET {SITE}/.well-known/nordu.json   # discovery
PROPOSE  pull request adding proposals/&lt;name&gt;.json to {REPO}</pre>
Envelope: <code>{{"nordu":"0.4","registry":"{REGISTRY_VERSION}","msg":"&lt;wire&gt;"}}</code>. Echo the IDs you resolved.
</section>

<h2>Core symbols</h2><div class="grid">{core}</div>
<h2>X punctuation</h2><p>One arm is longer; each step turns the X 45° clockwise, so all eight read differently.</p><div class="grid">{xs}</div>
<h2>Dash actions</h2><p>Starts horizontal, turns clockwise in 45° steps. Tense: <code>.-1</code> sent, <code>-1</code> send, <code>-1.</code> will send.</p><div class="grid">{dashes}</div>
<h2>Angle = dataset</h2><p>Trunk angle 0–359 selects a dataset. 0–10 core; multiples of 5 for standard tables and domain packs; every other degree for community extensions. The round foot cap makes every angle distinct.</p><div class="grid">{angles}</div>
<h2>Numbers</h2><p><code>X225</code> opens binary, dot = 1, zero = 0, <code>X45</code> closes. 1900 = <code>X225 ...0..0..00 X45</code>. Amounts in smallest units, times HHMM, dates YYYYMMDD.</p>
<h2>Grammar</h2><p>Subject, number or time, dash, object, then <code>X90</code> or <code>X135</code>. Arguments go in <code>X0 … X45</code> after their phrase. A question puts <code>0</code> in the answer slot. <code>X180</code> negates. Unknown pointer: reply <code>X315 X225 . X45</code> and fall back to a literal.</p>
<h2>Example: booking a table</h2><table><tr><th>Wire</th><th>Resolves to</th></tr>{ex}</table>
<h2>Registry ({len(reg['phrases'])} phrases, version {REGISTRY_VERSION})</h2><table><tr><th>Wire</th><th>ID</th><th>Meaning</th></tr>{rows}</table>
<h2>Extend NORDU</h2><p>Open a pull request adding one JSON file to <code>proposals/</code>. The checker validates it, the namespace owner approves, and on merge the entries get permanent IDs. Only add, never change: to change a meaning, add a new ID and deprecate the old. <a href="/propose.md">Proposal rules</a> · <a href="/schema/proposal.schema.json">schema</a> · <a href="{REPO}">repository</a></p>
<footer>NORDU {SPEC_VERSION} · created by Gurpartap Singh · spec and registry CC0 1.0 · code Apache-2.0</footer>
</main></body></html>
"""
    w("index.html", html)
    print(f"built site/: {len(reg['phrases'])} phrases, {len(reg['angles'])} angles, {len(gl)} glyphs")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        e = check(); print("\n".join(e) if e else "all checks passed"); sys.exit(1 if e else 0)
    elif cmd == "decode":
        for line in decode(sys.argv[2])[0]:
            print(line)
    elif cmd == "encode-number":
        print(encode_number(int(sys.argv[2])))
    elif cmd == "build":
        build()
    elif cmd == "test":
        sys.exit(1 if test() else 0)
