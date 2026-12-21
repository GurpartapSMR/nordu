// NORDU 0.5 reference decoder for JavaScript agents. NORDU License 1.0 (see https://github.com/GurpartapSMR/nordu/blob/main/LICENSE).
// Usage: const reg = await (await fetch("https://nordu.si/registry.json")).json();
//        const { lines, ids } = decode('@100.3(1900);', reg);
const TOKEN_RE = /"(?:[^"\\]|\\.)*"|@\d{1,3}\.\d{1,2}:\d+|@\d{1,3}\.\d{1,4}|\.?-[0-7]\.?|-?\d+|[(),;?!_~+.LFTV]|\S/g;
const ALPHABET = new Set('0123456789.@:(),;?!_~"-+LFTV ');
const ACTIONS = ["Do / run", "Send", "Get / fetch", "Create", "Update", "Cancel / delete", "Confirm", "Wait / hold"];
const PUNCT = { ";": "end statement", "?": "end question", "!": "not", "~": "error", "+": "attach", ",": "next argument", "_": "answer slot", ".": "known value" };
const BRANCH = { L: "l branch", F: "half t", T: "full t", V: "total" };

function decode(msg, reg) {
  const byWire = Object.fromEntries(reg.phrases.map(p => [p.wire, p]));
  const layers = Object.fromEntries(reg.dataset_layers.map(l => [`${l.angle}.${l.layer}`, l]));
  const toks = msg.match(TOKEN_RE) || [];
  const lines = [], ids = [];
  let depth = 0, m;
  for (const t of toks) {
    if (!t.startsWith('"') && [...t].some(c => !ALPHABET.has(c))) throw new Error(`character outside the NORDU alphabet in ${t}`);
    if (t.startsWith('"')) lines.push(`literal ${JSON.stringify(JSON.parse(t))}`);
    else if ((m = t.match(/^@(\d+)\.(\d+):(\d+)$/))) {
      const l = layers[`${+m[1]}.${+m[2]}`];
      if (!l) { lines.push(`UNKNOWN DATASET ${t} (reply ~1;)`); continue; }
      const ref = `@${+m[1]}.${+m[2]}:${+m[3]}`;
      ids.push(ref);
      lines.push(`${ref} [${l.dataset} ${+m[3]}] ${l.resolver.replace("{n}", m[3]).replace("{hex}", (+m[3]).toString(16).toUpperCase().padStart(4, "0"))}`);
    } else if (t.startsWith("@")) {
      const p = byWire[t];
      if (!p) lines.push(`UNKNOWN POINTER ${t} (reply ~1;)`); else { ids.push(p.id); lines.push(`${p.id} [${p.meaning}]`); }
    } else if (/^-?\d+$/.test(t) && (depth || !t.startsWith("-"))) lines.push(`number ${parseInt(t, 10)}`);
    else if ((m = t.match(/^(\.?)-([0-7])(\.?)$/))) {
      if (depth) throw new Error(`action ${t} inside arguments`);
      lines.push(`action ${ACTIONS[+m[2]]} (${m[1] ? "past" : m[3] ? "future" : "now"})`);
    } else if (t === "(") { depth++; lines.push("open arguments"); }
    else if (t === ")") { if (--depth < 0) throw new Error("unbalanced )"); lines.push("close arguments"); }
    else if (PUNCT[t]) lines.push(PUNCT[t]);
    else if (BRANCH[t]) lines.push(BRANCH[t]);
    else throw new Error(`malformed token ${t}`);
  }
  if (depth) throw new Error("unclosed (");
  return { lines, ids };
}

function splitArgs(s) {
  const out = []; let depth = 0, cur = "", q = false;
  for (const ch of s) {
    if (ch === '"' && !cur.endsWith("\\")) q = !q;
    if (!q && ch === "(") depth++;
    if (!q && ch === ")") depth--;
    if (!q && ch === "," && depth === 0) { out.push(cur.trim()); cur = ""; continue; }
    cur += ch;
  }
  out.push(cur.trim()); return out;
}

function expand(msg, reg) {
  for (const p of reg.phrases.filter(p => p.expands_to)) {
    const re = new RegExp(p.wire.replace(/[.@]/g, "\\$&") + "\\((.*?)\\)\\s*;");
    let m;
    while ((m = msg.match(re))) {
      const args = splitArgs(m[1]); let body = p.expands_to;
      for (let i = args.length; i >= 1; i--) body = body.split(`$${i}`).join(args[i - 1]);
      msg = msg.slice(0, m.index) + body + msg.slice(m.index + m[0].length);
    }
  }
  return msg;
}

if (typeof module !== "undefined") module.exports = { decode, expand };
if (typeof window !== "undefined") window.NORDU = { decode, expand };
