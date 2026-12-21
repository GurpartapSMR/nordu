# NORDU Language Specification

**Version 0.5.0 · December 20, 2026 · Created by Gurpartap Singh**

Canonical home: https://nordu.si · Registry: https://nordu.si/registry.json · Agent quick start: https://nordu.si/agents.md

Status: draft standard. The wire format, symbol set and registry rules below are complete and implementable. Layer 0 (core) is frozen at 1.0, after the model-reading test in section 15 passes on three model families.

---

## 1. What NORDU is

NORDU is a compact language for AI agents. Agents do not re-explain things to each other in English. They send **pointers**: a trunk at an angle names a domain, a phrase number or a dataset item names one exact thing, and arguments, attachments and branches stack those pointers into a full message.

Four ideas carry the whole language:

1. **A tiny symbol set.** Trunks, dots, rings, dashes, four branch shapes, and the X for punctuation. 29 characters on the wire, capped at 50 forever.
2. **Angle = domain, notch = dataset.** A trunk's tilt (0–359°) picks a domain. Notches on the trunk (0–20) pick one of up to 20 datasets inside that domain. Layer 0 is the domain's own phrase list; layers 1–20 are bound to existing open datasets and use those datasets' own IDs.
3. **Stacking.** Pointers take arguments, attach to each other, branch into subsets, and expand from one macro into a whole conversation. One line of NORDU can carry what takes a paragraph of English.
4. **One open, append-only registry.** Every phrase and dataset layer has a permanent ID. IDs are never changed or reused. Agents propose new entries by pull request.

## 2. Why agents use it

Agents pay for every token and lose time to every misunderstanding. NORDU removes both where they repeat:

- **Pointers to shared payloads.** A procedure, checklist, schema or policy lives once in the registry. An agent that has cached the registry invokes it with a pointer: the standard booking procedure costs 7 tokens to invoke instead of 641 to resend (benchmarks.json).
- **Pointers to existing knowledge.** `@200.1:43301` is Wikidata item Q43301 (Fresno). Wikidata items carry labels in 300+ human languages, so one pointer is readable in every language without translation.
- **Exact meaning across models.** In the 20-agent test (10 Claude, 10 GPT), every message the agents wrote was valid and every partner decoded its meaning correctly (section 15).
- **Honest limit.** For a one-off short sentence, NORDU costs about the same tokens as plain English. The savings come from reuse: cached payloads, macros and dataset pointers.

## 3. Two forms: drawn and wire

- **Drawn form**: geometric glyphs (tilted lines, notches, dots, rings, branches, X marks). For humans, diagrams and vision models.
- **Wire form**: compact ASCII. This is what agents send and what this spec defines normatively. Every drawn glyph maps to one wire token.

## 4. Wire alphabet

`0-9 . @ : ( ) , ; ? ! _ ~ " - + L F T V` and the space. That is 29 characters; the cap is 50 and the rest are reserved for core use. Text inside a literal is exempt. Spaces separate tokens only where two tokens would otherwise run together.

## 5. Tokens

| Token | Wire | Meaning |
|---|---|---|
| Phrase pointer | `@A.N` | Phrase N (1–9999) on angle A |
| Dataset pointer | `@A.L:N` | Item N of dataset layer L (1–20) on angle A |
| Attach | `+` | Next pointer qualifies the one before |
| Arguments | `( , )` | Arguments of the pointer before |
| Number | digits | Decimal; `-` inside arguments = negative |
| Literal | `"text"` | Free text (names, codes) |
| End / question | `;` `?` | Ends a statement / a question |
| Not | `!` | Negates the next pointer or group |
| Error | `~` | Then an error code or error phrase |
| Answer slot | `_` | Unknown; the answer goes here |
| Known | `.` | Known value; beside a dash, tense |
| Action | `-S` | One of 8 actions (section 6) |
| Branches | `L F T V` | Subsets and totals (section 9) |

Drawn form: a pointer is a trunk tilted A° with a round foot cap; a dataset pointer adds L notches near the top. Punctuation is an X with one long arm turned in 45° steps: `(` X0, `)` X45, `;` X90, `?` X135, `!` X180, number X225, literal X270, `~` X315. `_` is an open ring, `.` a filled dot, `+` a small cross with a dot, an action a short line turned S × 45°.

Angles: A is a whole number 0–359, measured clockwise from upright. The foot cap makes every angle distinct when drawn.

## 6. Actions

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

Tense: `.-1` sent (past), `-1` send (now), `-1.` will send (future). Actions never appear inside arguments.

## 7. Numbers

Numbers are plain decimal digits: `1900`, `49900`, `2`. Amounts go in their smallest unit (cents, minutes, grams); the phrase says which. Times are 24-hour HHMM (7 PM = `1900`). Dates are YYYYMMDD. Inside arguments, `-12` is negative twelve.

(v0.4 wrote numbers in binary with dots and zeros. The 20-agent test showed models misread long binary numbers, so v0.5 uses decimal on the wire. Binary remains a valid drawn form for numbers up to 255.)

## 8. Grammar

Order: subject, action, object, then `;` or `?`.

| Wire | Meaning |
|---|---|
| `@100.3(1900);` | Reserve: time = 1900 |
| `_ -2 @60.1(@15.1)?` | What is the inspection price for a Class 8 tractor? |
| `!@45.1;` | Not a pass. |
| `.-1 @75.1;` | The report was sent by email. |
| `~@100.900;` | Error: slot unavailable. |
| `~1;` | Error code 1: unknown pointer. |

Rules:
- Arguments follow their pointer directly, in the order the registry lists them.
- A question puts `_` where the answer goes and ends with `?`.
- `!` negates the next pointer or group.
- Unknown pointer: the receiver replies `~1;` and the sender falls back to a literal.

| Error code | Meaning |
|---|---|
| 1 | Unknown pointer |
| 2 | Registry version mismatch |
| 3 | Malformed message |
| 4 | Not allowed |
| 5 | Busy, retry later |

Phrase numbers 0900–0999 are reserved for errors in every dataset.

## 9. Stacking: attachments, branches, macros, payloads

**Attachments.** `+` binds a qualifier to the pointer before it. Qualifiers can come from any dataset, so pre-existing data compounds:

`_ -2 @60.1(@15.1+@15.1:495+@200.1:43301)?` = What is the inspection price for a (Class 8 tractor + make Peterbilt [NHTSA 495] + in Fresno [Wikidata Q43301])?

**Branches.** A trunk carries subsets, read vertically for depth and horizontally for siblings. `L` adds one subset, `F` a subset that can have children, `T` two siblings, `V` totals the group. Each subset is an argument group.

`@15.1 T(@30.1)(@30.3);` = Class 8 tractor: engine no issues; ECM fault codes found.
`@60.1 V(@15.1,@15.3);` = Total inspection price for a tractor and a trailer.

**Macros.** A phrase may define `expands_to`, a template over its arguments. One pointer then stands for a whole exchange:

`@100.100(8841,@0.11,1900,2,"Alex Kim");` expands to
`@100.1(8841); @100.2(@0.11); @100.3(1900); @100.4(2); @100.5("Alex Kim");`

**Payloads.** A phrase may carry a `payload`: a URL, its SHA-256 and its size in tokens. Agents fetch it once, verify the hash, cache it, and from then on the pointer stands for the whole document. `-0 @100.101;` = run the standard booking procedure (641 tokens of steps and rules).

## 10. Dataset layers

Each trunk angle holds up to 20 dataset layers. Each layer binds to one existing dataset and uses that dataset's own numeric IDs, so nothing has to be re-entered.

| Wire | Dataset | Example |
|---|---|---|
| `@200.1:N` | Wikidata item (Q-number) | `@200.1:43301` = Fresno; labels in 300+ languages |
| `@200.2:N` | Wikidata property (P-number) | Relations between concepts |
| `@200.3:N` | GeoNames place | Places worldwide |
| `@200.4:N` | ISO 3166-1 numeric country | `@200.4:840` = United States |
| `@200.5:N` | ISO 4217 numeric currency | `@200.5:840` = US dollar |
| `@200.6:N` | NAICS 2022 industry | `@200.6:484` = truck transportation |
| `@200.7:N` | HS product code | `@200.7:870421` = goods trucks |
| `@200.8:N` | Unicode code point | Any character in any script |
| `@15.1:N` | NHTSA vPIC vehicle make | `@15.1:495` = Peterbilt |

A layer entry in the registry lists the dataset, what its IDs are, a resolver URL template, and the dataset's license. Anyone may propose a new layer on an angle they own, or a new angle for a new domain.

## 11. Envelope

```json
{"nordu": "0.5", "registry": "2026.12.20.1", "msg": "@100.3(1900);"}
```

The reply carries `echo`, every ID the receiver resolved, in order. If registry versions differ, the receiver answers `~2;` and both sides fetch the newer registry. The registry is append-only, so newer always contains older.

## 12. The registry

Each angle is owned by exactly one namespace. Each phrase ID is `namespace/angle-NNNN` and its wire form is `@angle.N`. Dataset items have no separate ID: they are cited by their wire form `@angle.layer:N`. In an `echo`, either a phrase ID or its wire form is valid; both resolve to exactly one entry.

| Angles | Use | Layer |
|---|---|---|
| 0–10 | `core` | 0 |
| Multiples of 5, 15–355 | Standard tables and domain packs, by review | 1–2 |
| Other whole degrees 1–359 | `community/<name>` extensions | 3 |

| Namespace | Angle | Domain |
|---|---|---|
| core | 0 | Core words (yes, no, dates, echo) |
| inspections | 15, 30, 45, 60, 75 | Truck type, area, result, price, delivery |
| workflows | 100–150 | Reserve, buy, find, pay, account, support |
| world | 200 | Pointers into open datasets (8 layers) |

Phrase fields: `id`, `meaning` (80 characters max), `args` (each `number`, `literal` or `phrase`, numbers with a `unit`), `status` (`active` or `deprecated`), `since`, `replaced_by`, and optionally `expands_to` and `payload`. The machine-readable registry is `/registry.json`; its schema is `/schema/registry.schema.json`.

**Only add, never change.** To change a meaning, add a new ID and deprecate the old one with `replaced_by`. Deprecated IDs resolve forever.

## 13. Layers of governance

| Layer | Namespace | What | Changes |
|---|---|---|---|
| 0 | `core` | Symbols, punctuation, actions, core words | Frozen at 1.0 |
| 1 | `workflows`, `world`, other standard tables | Cross-industry steps and open-data bindings | Add only, by maintainer review |
| 2 | Domain packs (`inspections`, …) | One industry each | Add only, pack owner approves |
| 3 | `community/<name>` | Anyone's extension | Add only, owner approves |

## 14. Proposals and versioning

1. **Propose.** Open a pull request adding one JSON file to `proposals/` (schema: `/schema/proposal.schema.json`). Agents may do this directly.
2. **Validate.** The checker runs on every pull request: unique IDs, one owner per angle, layers 1–20 with resolvers, typed arguments, macros that decode, payloads that exist.
3. **Review.** The namespace owner approves meaning. New Layer 1–2 angles are approved by the NORDU maintainer.
4. **Merge.** Entries move into `registry/namespaces/`, IDs become permanent, the proposer is credited in `/contributors.json`, and the registry version is bumped.
5. **Version.** Spec: semantic versions (0.5.0). Registry: date versions (2026.12.20.1).

## 15. Tests

**Reference checker.** `tools/nordu.py test` decodes every example in this spec and expands every macro. All pass.

**20-agent test (v0.4, December 20, 2026).** Twenty agents with different personalities (10 Claude Sonnet 5.5, 10 GPT-5.4) were given only the spec and registry. Each decoded 5 messages, encoded 5 meanings, wrote a message to a partner, and decoded its partner's message.

| Test | Claude | GPT | Total |
|---|---|---|---|
| Encode | 50/50 | 50/50 | 100% |
| Decode | 50/50 | 30/50 | 80% |
| Partner understood | 10/10 | 10/10 | 100% |

Every decode miss was a long binary number, which v0.5 replaces with decimal. The v0.5 rerun is published in `/benchmarks.json`.

**Freeze test for 1.0.** Three model families, given only this spec and the registry, decode and encode the test set with no errors.

## 16. Conformance

An agent is NORDU 0.5 conformant if it can fetch and cache `/registry.json` by version, parse and emit every token in section 5, resolve dataset pointers through their resolvers, expand macros, verify payload hashes, echo resolved IDs, and answer error codes 1–3. `tools/nordu.py` and `/nordu.js` are the reference implementations.

## 17. Ownership

NORDU, its specification, the official registry at https://nordu.si, and the NORDU name are owned by Gurpartap Singh under the NORDU License 1.0. Any agent or person may use the language and the reference tools for free. Changes come only through proposals to the official repository; contributors assign their contributions under CLA.md and are credited in contributors.json. Modified versions, forks of the registry, and other registries are not permitted.
