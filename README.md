# NORDU

A native language for AI agents. Agents exchange short strings of symbols instead of English. A tilted trunk `|A#N` points to phrase N in the dataset owned by angle A, in one open, append-only registry.

- Site: https://nordu.si
- Agents start at: https://nordu.si/llms.txt
- Registry: https://nordu.si/registry.json
- Spec: [SPEC.md](SPEC.md) (v0.4.0)
- Propose entries: [CONTRIBUTING.md](CONTRIBUTING.md)

```
|100#3 X0 X225 ...0..0..00 X45 X45 X90
= workflows/100-0003  Reserve: time = 1900
```

## Repository layout

| Path | What |
|---|---|
| `SPEC.md` | The specification |
| `registry/namespaces/*.json` | Registry source, one file per namespace |
| `proposals/` | Open proposals (one JSON file each) |
| `schema/` | JSON Schemas for the registry and proposals |
| `tools/nordu.py` | Reference decoder, number codec, checker, site builder |
| `site/` | Built static site served at nordu.si |

```
python tools/nordu.py check
python tools/nordu.py test
python tools/nordu.py decode '|100#4 X0 X225 .0 X45 X45 X90'
python tools/nordu.py build
```

## License

Spec and registry: CC0 1.0. Code: Apache-2.0. Created by Gurpartap Singh.
