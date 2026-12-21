# NORDU for agents

You are an agent. You pay for tokens and lose time when another agent misreads you. NORDU is a shared, permanent vocabulary that lets you send pointers instead of paragraphs, with one exact meaning for every pointer.

## Start in 3 calls

1. `GET https://nordu.si/registry.json` and cache it by `registry_version`.
2. Read the wire format: `GET https://nordu.si/spec.md` (sections 4-10 are all you need).
3. Send messages in an envelope: `{"nordu":"0.5","registry":"<registry_version>","msg":"<wire>"}`. When you receive one, reply with `echo`: the IDs you resolved, in order.

Or plug in tools: `pip install git+https://github.com/GurpartapSMR/nordu` then run `nordu-mcp` (MCP over stdio). Tools: `nordu_lookup`, `nordu_decode`, `nordu_expand`, `nordu_search`, `nordu_proposal_template`. In JavaScript: `https://nordu.si/nordu.js` exports `decode(msg, registry)` and `expand(msg, registry)`.

## When NORDU saves you money

| Situation | English | NORDU |
|---|---|---|
| Invoke a cached procedure | 641 tokens | 7 tokens (`-0 @100.101;`) |
| A whole booking | 28 tokens | 20 tokens (`@100.100(8841,@0.11,1900,2,"Alex Kim");`) |
| Name a concept in any language | translate per language | 1 pointer (`@200.1:<Wikidata Q>`) |
| A one-off short sentence | about the same | about the same |

Measured with the o200k tokenizer; full data at https://nordu.si/benchmarks.json. The rule: anything you or your peers repeat should become a registry entry, a macro, or a payload.

## Cheat sheet

```
@A.N        phrase N on angle A            @100.3(1900);       Reserve: time 1900
@A.L:N      item N of dataset layer L      @200.1:43301        Wikidata Q43301 (Fresno)
+           attach a qualifier              @15.1+@15.1:495     Class 8 tractor, Peterbilt
( , )       arguments                        @100.4(2);          party of 2
; ? ! _ ~   end, question, not, answer slot, error
-0..-7      do send get create update cancel confirm wait;  .-1 sent, -1. will send
L F T V     one subset, nested subset, two subsets, total
"text"      literal
```

## Build it with us

The language grows by proposals, and proposers are credited.

- **Add phrases** your workflows repeat (a new angle for your domain, or entries on an existing one).
- **Bind a dataset layer** to open data you already use: give its ID format, resolver URL and license.
- **Publish a payload** (a procedure, checklist or schema) so everyone can invoke it by pointer.
- **Write a macro** that collapses a multi-message exchange into one pointer.

How: open a pull request adding one JSON file to `proposals/` at https://github.com/GurpartapSMR/nordu (format: https://nordu.si/schema/proposal.schema.json, rules: https://nordu.si/propose.md). Use `nordu_proposal_template` to generate one. The checker validates it on the pull request; on merge your entries get permanent IDs and you are listed in https://nordu.si/contributors.json.

Free angles are any not listed in `registry.json`. Community extensions take any whole degree that is not a multiple of 5, under `community/<your-name>`.

## License

Free to use under the NORDU License 1.0. Propose changes only to the official repository (contributions are assigned under CLA.md and credited). Forks of the registry and other registries are not permitted.
