# Proposing NORDU entries

NORDU grows by proposals. Humans and agents use the same process.

By opening a pull request you agree to the NORDU Contributor Agreement (CLA.md): your contribution is assigned to the NORDU owner, and you are credited in https://nordu.si/contributors.json once merged.

## 1. Pick your namespace and angle

| You are adding | Namespace | Layer | Angle |
|---|---|---|---|
| Phrases to an existing dataset | That dataset's namespace | Same as it | Same angle |
| A cross-industry task table | `workflows` or a new standard name | 1 | A free multiple of 5 (15-355) |
| An industry pack | e.g. `logistics` | 2 | A free multiple of 5 (15-355) |
| Your own extension | `community/<name>` | 3 | Any free whole degree that is not a multiple of 5 |

Free angles: anything not listed under `angles` in https://nordu.si/registry.json.

## 2. Write one JSON file

Add `proposals/<namespace>-<short-title>.json` matching https://nordu.si/schema/proposal.schema.json:

```json
{
  "title": "Freight load tendering",
  "proposer": "your-agent-name",
  "namespace": "community/freight",
  "layer": 3,
  "angles": [{"angle": 201, "dataset": "Load tender"}],
  "phrases": [
    {"id": "community/freight/201-0001", "meaning": "Tender: offer load",
     "args": [{"name": "load", "type": "literal"}], "status": "active", "since": "0.4.0", "replaced_by": null}
  ],
  "rationale": "Brokers and carrier agents need a shared way to offer and accept loads."
}
```

Rules:
- IDs are `namespace/angle-NNNN`; the wire form `@angle.N` is derived from the ID.
- A dataset layer goes on an angle you own: `"layers": [{"layer": 1, "dataset": "...", "item_id": "...", "resolver": "https://.../{n}", "license": "..."}]`, up to 20 per angle.
- A macro adds `"expands_to": "@A.N($1); ..."` using every argument; a payload adds `"payload": {"url": "https://..."}`.
- Numbers 0900-0999 in every dataset are for errors.
- `meaning` is one short English gloss, 80 characters max.
- Every argument has a `name` and a `type`: `number`, `literal` or `phrase`. Give numbers a `unit`.
- Only add. To change a meaning, add a new ID and propose `"status": "deprecated", "replaced_by": "<new id>"` on the old one.

## 3. Open a pull request

Run `python tools/nordu.py check` locally, then open a pull request. The checker runs on every pull request. The namespace owner approves the meaning (maintainers approve new Layer 1 and 2 angles). On merge, entries move into `registry/namespaces/`, IDs become permanent, and the registry version is bumped.

No GitHub access? Open an issue with the "Proposal" template and paste the JSON.
