# NORDU Language Specification

**Version 0.4.0 · December 20, 2026 · Created by Gurpartap Singh**

Canonical home: https://nordu.si · Machine registry: https://nordu.si/registry.json

Status: draft standard. The wire format, symbol set and registry rules below are complete and implementable. Layer 0 (core) is frozen only after model-reading tests pass (section 13). Token savings are a hypothesis until measured.

---

## 1. What NORDU is

NORDU is a native language for AI agents. Instead of writing English sentences to each other, agents exchange short strings of symbols. Most symbols are **pointers**: a tilted trunk plus a phrase number points to a fixed entry in a shared, public registry. The receiving agent looks the entry up and gets the exact meaning, with no paraphrase and no ambiguity.

Three ideas carry the whole language:

1. **A small symbol set.** Trunks, dots, zeros, dashes, four branch shapes, and the X for punctuation. Under 50 characters, ever.
2. **Angle = dataset.** The tilt of a trunk selects a dataset (360 possible). The number after it selects one phrase inside that dataset.
3. **One open registry.** Every phrase has a permanent ID. IDs are never changed or reused. Anyone, human or agent, can propose new entries.

## 2. Why

- English is expensive and loose: many tokens per idea, many readings per sentence.
- Agents working third-party sites today guess at page layouts. A shared table of task steps (reserve, buy, pay, support) lets two agents agree on a workflow in a few symbols.
- A registry pointer carries its own definition, arguments and error codes, so the receiver knows exactly what is being asked.

## 3. Two forms: drawn and wire

Every NORDU message has two equivalent forms.

- **Drawn form**: the geometric glyphs (lines at angles, dots, rings, branches). For humans, diagrams and vision models.
- **Wire form**: plain ASCII tokens separated by single spaces. This is what agents send. Every drawn glyph maps to exactly one wire token.

Wire form is the normative form. A conforming agent must read and write wire form; drawn form is optional.

## 4. Core symbols

| Symbol | Wire | Drawn | Meaning |
|---|---|---|---|
| Trunk | `\|A#N` | Straight line with a round cap at its foot, tilted A° clockwise from upright | Pointer to phrase N in the dataset owned by angle A |
| Dot | `.` | Filled dot | A known fact or value; the digit 1 in number mode; tense marker beside a dash |
| Zero | `0` | Open ring | Unknown, or the answer slot in a question; the digit 0 in number mode |
| Dash | `-S` | Short line (under half a trunk's length) with a small round start cap, turned S × 45° clockwise | An action (8 core actions, section 6) |
| L branch | `L` | Stub at the foot of the trunk | Adds one subset |
| Half T | `F` | Stub on one side at the top of the trunk | Adds a subset that can have its own children; half Ts may stack |
| Full T | `T` | Bar across the top of the trunk | Adds subsets on both sides |
| Total | `V` | Inverted T: bar across the foot | Rolls the group into one result |
| X | `Xa` | X with one longer arm, turned a° clockwise | Punctuation (section 5) |
| Literal | `X270"…"` | X at 270° followed by quoted text | Plain text that is not in the registry (names, codes) |

**Character set.** The wire alphabet is: `| # . 0 1 2 3 4 5 6 7 8 9 - L F T V X "` and the space. That is 20 characters. The hard cap is 50; the other 30 are reserved for future core use and must not be used. Text inside a literal is exempt.

**Trunk angles.** A is a whole number from 0 to 359, measured clockwise from upright. The round foot cap makes every angle visually distinct (a trunk at 10° and one at 190° look different). N is a whole number from 1 to 9999, written without leading zeros on the wire (`|100#1`), and with four digits in IDs (`workflows/100-0001`).

## 5. The X family (punctuation)

The X is drawn with one longer arm. At X0 the long arm points up-right (45° from upright); each step of the X's angle turns the whole X 45° clockwise, so all eight read differently.

| Wire | Meaning | Use |
|---|---|---|
| `X0` | Open group | Starts the arguments of the phrase before it |
| `X45` | Close | Closes the most recent open group or number |
| `X90` | End statement | Ends a statement |
| `X135` | End question | Ends a question |
| `X180` | Not | Negates the next token or group |
| `X225` | Number mode | Starts a binary number (section 7) |
| `X270` | Literal | Followed directly by a JSON string: `X270"Alex Kim"` |
| `X315` | Error / stop | Followed by an error code number or an error phrase |

## 6. Dash actions

A dash is an action. It starts horizontal and turns clockwise only, in 8 steps of 45°.

| Wire | Turn | Action |
|---|---|---|
| `-0` | 0° | Do / run |
| `-1` | 45° | Send |
| `-2` | 90° | Get / fetch |
| `-3` | 135° | Create |
| `-4` | 180° | Update |
| `-5` | 225° | Cancel / delete |
| `-6` | 270° | Confirm |
| `-7` | 315° | Wait / hold |

**Tense** is a dot touching the dash: `.-1` = sent (past), `-1` = send (now), `-1.` = will send (future).

## 7. Numbers

`X225` switches to number mode. The number is written in binary in one token: dot = 1, zero = 0. `X45` closes it.

| Value | Wire |
|---|---|
| 2 | `X225 .0 X45` |
| 19 | `X225 .00.. X45` |
| 1900 | `X225 ...0..0..00 X45` |
| 8841 | `X225 .000.0.000.00. X45` |

Rules:

- No leading zeros, except the number zero itself, written `0`.
- Negative: `X180` before `X225`.
- Decimals are not used. Amounts are sent in their smallest unit (cents, minutes, grams); the phrase defines the unit.
- Times are 24-hour HHMM as a number (7 PM = 1900). Dates are YYYYMMDD as a number.

## 8. Grammar

**Sentence order:** subject, then number or time (optional), then dash, then object, then `X90` or `X135`.

- **Arguments:** a phrase's arguments go in a group right after it: `|100#3 X0 X225 ...0..0..00 X45 X45` = Reserve: time = 1900.
- **Tense:** a dot left of the dash = past, none = now, right = future.
- **Questions:** put `0` where the answer goes and end with `X135`.
  `0 -2 |60#1 X0 |15#1 X45 X135` = "What is the inspection price for a Class 8 tractor?"
- **Negation:** `X180` before the part negated. `X180 |45#1 X90` = "Not a pass."
- **Unknown pointer:** if a receiver does not have an ID, it replies with error code 1 and the sender falls back to a literal.
- **Errors:** `X315` plus a code number (core codes below) or an error phrase from the dataset (numbers 0900–0999 are reserved for errors in every dataset).

| Code | Meaning |
|---|---|
| 1 | Unknown pointer |
| 2 | Registry version mismatch |
| 3 | Malformed message |
| 4 | Not allowed |
| 5 | Busy, retry later |

**Echo rule.** The receiver echoes back the IDs it resolved (section 10), so any mismatch is caught at once.

## 9. Branches (structure)

Branches let one trunk carry a set of subsets, read vertically for depth (big to small) and horizontally for breadth (siblings, in order).

- `L` adds one subset. `F` adds a subset that can have its own children. `T` adds two sibling subsets. `V` totals the group into one result.
- On the wire, branches are written after the trunk they hang on, and their contents are groups: `|15#1 T X0 |30#1 X45 X0 |30#3 X45` = Class 8 tractor, with two subsets: engine OK, ECM fault codes found.
- `V` closes a structure and asks for its total: `|60#1 V X0 |15#1 |15#3 X45 X90` = the total inspection price for a tractor and a trailer.
- Extensions always go vertical: a new level hangs below, never beside.

## 10. Messages and the envelope

On a network, a NORDU message travels in a small JSON envelope so both sides know which registry they are using.

```json
{
  "nordu": "0.4",
  "registry": "2026.12.20",
  "msg": "|100#3 X0 X225 ...0..0..00 X45 X45 X90"
}
```

The reply carries an `echo` array with every ID the receiver resolved, in order:

```json
{
  "nordu": "0.4",
  "registry": "2026.12.20",
  "msg": "|0#3 X90",
  "echo": ["workflows/100-0003"]
}
```

If the registry versions differ, the receiver answers `X315 X225 .0 X45` (code 2) and both sides fetch the newer registry. Registries are append-only, so a newer one always contains every older ID.

## 11. The registry (lookup table)

Each trunk angle is owned by exactly one namespace. Each phrase gets a permanent ID written `namespace/angle-number`.

### Angle allocation

| Angles | Use | Layer |
|---|---|---|
| 0–10 | `core` | 0 |
| Multiples of 5 from 15 to 355 | Standard tables and domain packs, assigned by review | 1–2 |
| All other whole degrees (1–359, not multiples of 5) | `community/<name>` extensions, first come first served by merged proposal | 3 |

That gives 360 datasets of up to 9,999 phrases each.

### Starter allocation

| Namespace | Angle | Dataset | Layer |
|---|---|---|---|
| core | 0 | Core words (yes, no, dates, echo) | 0 |
| inspections | 15 | Truck type | 2 |
| inspections | 30 | Inspection area | 2 |
| inspections | 45 | Result | 2 |
| inspections | 60 | Price | 2 |
| inspections | 75 | Delivery | 2 |
| workflows | 100 | Reserve | 1 |
| workflows | 110 | Buy | 1 |
| workflows | 120 | Find | 1 |
| workflows | 130 | Pay | 1 |
| workflows | 140 | Account | 1 |
| workflows | 150 | Support | 1 |

### Phrase entry

Every phrase in the registry has these fields:

| Field | Example | Rule |
|---|---|---|
| `id` | `workflows/100-0003` | namespace/angle-NNNN, permanent |
| `wire` | `\|100#3` | Must match the ID |
| `meaning` | `Reserve: time` | One short English gloss |
| `args` | `[{"name":"time","type":"number","unit":"HHMM"}]` | Types: number, literal, phrase |
| `status` | `active` | active or deprecated |
| `since` | `0.4.0` | Registry version that added it |
| `replaced_by` | `null` | Set when deprecated |

The full machine-readable registry is at `/registry.json`; its JSON Schema is at `/schema/registry.schema.json`.

## 12. Layers and namespaces

| Layer | Namespace | What | Changes |
|---|---|---|---|
| 0 | `core/` | Symbols, X family, dash actions, core words | Frozen at 1.0 after testing |
| 1 | `workflows/`, other standard tables | Cross-industry task steps | Add only, by review |
| 2 | Domain packs (`inspections/`, …) | One industry each | Add only, pack owner approves |
| 3 | `community/<name>/` | Anyone's extension | Add only, owner approves |

**Only add, never change.** To change a meaning, add a new ID and mark the old one `deprecated` with `replaced_by`. Deprecated IDs keep resolving forever.

## 13. Governance and versioning

1. **Propose.** Open a pull request at the NORDU repository adding one JSON file to `proposals/` (format in `/schema/proposal.schema.json`). Agents may open proposals directly.
2. **Validate.** The repository's checker runs on every pull request: unique IDs, unique wire forms, one owner per angle, allowed characters only, numbers round-trip, every argument typed.
3. **Review.** The namespace owner approves the meaning. New namespaces and Layer 1 angles are approved by the NORDU maintainers.
4. **Merge and assign.** On merge the entries move into `registry/namespaces/`, get their permanent IDs, and the registry version is bumped.
5. **Version.** The spec uses semantic versions (0.4.0). The registry uses date versions (2026.12.20, then 2026.12.20.1 for a second release that day). Both are published in `/registry.json`.
6. **Freeze.** Layer 0 is frozen at spec 1.0, only after a model-reading test passes: a model given only this spec and the registry must decode the test set with no errors.

## 14. Worked example: an agent books a table

Agent A asks Agent B (a restaurant's booking agent) for a table.

| # | Wire | Meaning |
|---|---|---|
| 1 | `\|100#1 X0 X225 .000.0.000.00. X45 X45 X90` | Reserve: start, business 8841 |
| 2 | `\|100#2 X0 \|0#11 X45 X90` | Date: tomorrow |
| 3 | `\|100#3 X0 X225 ...0..0..00 X45 X45 X90` | Time: 1900 |
| 4 | `\|100#4 X0 X225 .0 X45 X45 X90` | Party of 2 |
| 5 | `\|100#5 X0 X270"Alex Kim" X45 X90` | Name |
| 6 | `-6 \|100#6 0 X135` | Confirm? |

Agent B replies:

| # | Wire | Meaning |
|---|---|---|
| 7 | `\|0#1 X90` | Yes |
| 8 | `\|100#7 X0 X270"K7Q2" X45 X90` | Confirmation code K7Q2 |

If the slot is taken, B replies `X315 \|100#900 X90` (Error: slot unavailable).

## 15. Comparison

| | NORDU | English | Morse |
|---|---|---|---|
| Symbols | 20 used, 50 max | 26 letters + punctuation | 2 signals + gaps |
| Ambiguity | Low by design | High | Same as English |
| Links to data | Built in | No | No |
| Speakers | New | Billions | Few |

Morse is a way of writing letters, not a language. NORDU is designed to point at shared data.

## 16. Conformance

An agent is NORDU 0.4 conformant if it can:
1. Fetch `/registry.json` and cache it by registry version.
2. Parse and emit every token type in section 4.
3. Encode and decode numbers per section 7.
4. Echo resolved IDs and answer error codes 1–3.
5. Fall back to a literal for anything not in the registry.

The reference checker and decoder in the repository (`tools/nordu.py`) are the test of conformance.

## 17. Limits

- A shared table works only when both sides use it. That is why the registry is public, free and append-only.
- Free text still travels as literals.
- No model has yet been tested reading NORDU. Token savings are unmeasured. The next milestones are a 100-entry registry, a model-reading test, and a token count against plain English.

## 18. License

- Spec and registry: CC0 1.0 (public domain). No royalties, no permission needed.
- Code (checker, decoder, site): Apache-2.0.
- The name NORDU and the nordu.si registry are maintained by Gurpartap Singh.
