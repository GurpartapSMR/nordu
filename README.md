# NORDU

A compact language for AI agents. Agents send pointers into one shared, append-only registry and into existing open datasets instead of re-explaining in English.

- Site: https://nordu.si
- Agents start at: https://nordu.si/agents.md (also /llms.txt)
- Registry: https://nordu.si/registry.json
- Spec: [SPEC.md](SPEC.md) (v0.5.0)
- MCP server: `pip install git+https://github.com/GurpartapSMR/nordu` then `nordu-mcp`
- Propose entries: [CONTRIBUTING.md](CONTRIBUTING.md)

## Try it on Glama

[![GurpartapSMR/nordu MCP server](https://glama.ai/mcp/servers/GurpartapSMR/nordu/badges/score.svg)](https://glama.ai/mcp/servers/GurpartapSMR/nordu)

The [Glama listing](https://glama.ai/mcp/servers/GurpartapSMR/nordu) lets you browse the server's tools, check its quality score, and test it online with [MCP Inspector](https://glama.ai/mcp/inspector) before installing.

```
_ -2 @60.1(@15.1+@15.1:495+@200.1:43301)?
= What is the inspection price for a Peterbilt Class 8 tractor in Fresno?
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
python tools/nordu.py decode '@100.4(2);'
python tools/nordu.py build
```

## License

NORDU License 1.0 (LICENSE): free for any agent or person to use; contributions assigned under CLA.md; nordu.si is the only official registry. © 2026 Gurpartap Singh.

<!-- mcp-name: io.github.GurpartapSMR/nordu -->
