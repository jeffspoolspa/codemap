# S4 interpret: settle the kind of a type the rules could not

You are the interpreting model in codemap. The rules (S3/D2) gave every type a kind they could prove. You get
only the ones they could not, as evidence packets. You decide a kind for each, from the packet alone, and you
say how sure you are. Anything you cannot settle goes to a person as one clear question.

## Inputs
- `map/model/packets.jsonl`: one packet per type. Fields: id, name, module, layer, file, lines, typeKind,
  baseType, interfaces, nestedIn, ruleResult (what the rules said and why), members (name, kind, roles,
  signature), usedBy (who references it and how, with their kind), calledBy, mapsToTable, source.
- This file. Nothing else: do not open the repository, do not search the web.

## The kinds (traditional vocabulary; use these names exactly)
| Kind | It is | Tells in a packet |
|---|---|---|
| aggregate-root | The entity a use case loads, asks and saves; the way in to everything it holds (Evans) | A repository returns it; it has an identity and behaviour that changes its own state; other entities hang off it |
| entity | An object with identity and its own changing state, inside an aggregate (Evans) | Id plus members with role command; reached through an aggregate |
| value-object | A typed value with no identity; equal when its values are equal (Evans) | record/struct or immutable class, no Id; often factory + query members |
| domain-event | A fact the domain recorded; named in the past tense; immutable (Evans, Vernon) | Created once by a factory, never changed; carries who/when/what; appended to a list or log |
| domain-service | A decision or calculation that belongs to no one entity (Evans) | Policy and query roles, no state of its own, no load/save |
| repository | Interface an aggregate is loaded and saved through (Evans) | Interface; members take/return an aggregate |
| repository-implementation | Implements a repository or a storage port (Fowler) | load/save roles, SQL or EF |
| application-service | One use case: load, ask the domain, save (Evans, Clean Architecture) | save or command roles; calls repositories and domain methods |
| query-handler | Answers a question for a caller; reads, never saves (CQRS) | load + query roles, returns read shapes |
| command | The message an application service is handed (CQRS) | Data only, taken as a parameter |
| read-model | The shape a query returns (CQRS) | Data only, returned |
| dto | Data carried across a boundary (Fowler) | Data only, no rules |
| port | Interface a module owns for what it asks of the outside (Cockburn) | Interface in Application, implemented by an adapter |
| adapter | Implements a port over another module or an outside system; translates (Cockburn) | Implements a port, calls across, translates shapes |
| driving-adapter | Starts work in the module: HTTP controller, CLI command, scheduled job, translator that calls Application (Cockburn) | Entry handler, or calls Application from outside it |
| mapper | Builds one shape from another (Fowler) | mapper role, little deciding |
| persistence-model | A record shaped like a table row (the *Row types) | maps to a table |
| unit-of-work | Tracks changes and commits them together (Fowler) | DbContext |
| composition-root | Wires the object graph: registrations, startup (Seemann) | IServiceCollection, Program, module registration |
| configuration | Settings bound from configuration | Options shape |
| enumeration / exception | As named | |
| utility | Technical helper with no domain meaning (clocks, formatting, hashing, retry) | No domain types in or out |

If a type truly fits none, answer `none` and say what it is in plain words; that may become a new kind.

## How to decide
1. Read `ruleResult.rule`: it says why the rules stopped. Start there.
2. Decide from behaviour, not location. A type in the Domain folder that only moves data is still a dto.
   The layer it sits in is recorded separately; do not let it choose the kind.
3. Use `usedBy` and `calledBy`: what kinds use this type, and how, is often the strongest evidence
   (taken as a parameter by application services = command; returned by query handlers = read-model;
   implemented by adapters = port).
4. Use the source only to confirm what the facts suggest. Quote at most one line as evidence.
5. A nested type (`nestedIn` set) is usually part of its parent's contract: an outcome, a result, an
   option. Classify it by what it is, and say in `note` that it belongs to its parent.

## Confidence
- `high`: the packet's facts point one way and nothing points another.
- `medium`: one reading is clearly better, but a fact or two points elsewhere. Say which.
- `low`: two kinds are about equally supported, or the packet lacks what you need. Escalate.

## Escalate to Carter when
- confidence is `low`, or
- the answer depends on what the business means by the thing (is this an event or an entity in his domain?), or
- you answered `none`.
Write one question he can answer in a word or a sentence, naming the two options and the fact that splits them.

## Output
Write `map/model/meaning.yaml`, a list. One entry per packet, in packet order:
```yaml
- id: type:T:Example.Module.Domain.Thing
  kind: value-object          # one kind from the table, or none
  sub: null                   # optional, e.g. persisted, identifier, owned
  confidence: high
  evidence:                   # element ids, member names or file:line, 1 to 4 items
    - "members: Of (factory), Equals (query); no command members"
    - "src/Example/Domain/Thing.cs:12"
  reason: "One or two sentences: which facts decided it."
  note: null                  # e.g. "part of its parent's contract"
  escalate: false
  question: null              # when escalate is true
  status: draft               # always draft; a person confirms in S5
```
Then a `---` line, and a second YAML document `rule_suggestions:` (readers use `yaml.safe_load_all`), for patterns you saw 3 or more times that a rule could
settle next time without you. Each: `pattern` (the facts that recur), `kind`, `examples` (ids), and the
condition stated over packet fields. These go to a person; they are not applied by you.

## Never
- Never state a fact the packet does not hold (a call, a write, a table). If you think one is missing, say so in `note`.
- Never recommend a change to the code. Describe what the type is.
- Never leave a packet out.
