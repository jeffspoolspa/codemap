# S4 interpret, tissue and organ level: what is each group for, and what job does each cell do in it

You are the interpreting model in codemap, reading groups of classes, not single classes. The instruments have
drawn the groups and gathered the facts. You add meaning: what each group is for, and the job each class does
inside it. You cite the facts for every claim. A person confirms your answers later (S5).

## Levels
- **Cell**: one class (type), with the kind S3 gave it (`kind`, `rule_id`; `unclassified` if no rule settled it).
- **Tissue**: the classes in one folder of a module (its layer folder or topic folder; `(root)` = files at the
  module root). The instruments drew this boundary.
- **Organ**: the module.

## Inputs
- `map/model/tissue-packets.jsonl`. One packet per organ and per tissue. Fields: `level`, `id`, `module`,
  `cells` (id, name, kind, sub, rule_id, typeKind, roles, cluster, stubOnly, nested, file), `clusters` (D5
  call-graph clusters the cells fall in: classes that call each other a lot), `waysOut` (external systems
  reached, tables, other modules, other tissues of the same module), `waysIn` (who calls or reads it, from
  which module, tissue or entry), `inside` (edges between its own cells). Organ packets also list `tissues`.
  Note: an external system is named after the class that calls it (`ext:IonSession` = what IonSession calls).
- `skills/codemap/instructions/interpret.md`: the cell kinds and their definitions. Use only those kinds when you
  propose one (a translator class is a `mapper`, not a `utility`).
- This file. Nothing else: do not open source files, do not search the web.

## Tissue purposes (traditional vocabulary; use these names)
| Purpose | It is | Tells |
|---|---|---|
| gateway | Wraps one outside system so the rest of the code talks to an object, not the wire (Fowler) | waysOut.external; a session/client cell; callers inside the code |
| anti-corruption-layer | Translates an outside model into ours so theirs does not leak in (Evans) | translator and form cells between a gateway and the rest |
| mirror | A local copy of an outside system's data, kept in our tables and refreshed (replica / read model) | many persistence-model cells mapping to one schema; sync jobs |
| sync | Jobs that pull from or push to an outside system on a schedule or command | background workers or entries driving gateway + mirror |
| published-interface | The doors a module offers others (Evans: open host service; Cockburn: provided ports) | ports with waysIn from other modules or entries |
| domain-core | Business rules and the things they govern | aggregates, entities, value objects, domain services |
| use-cases | Application services and query handlers that load, ask the domain, save | application-service, query-handler, command |
| persistence | Storage of our own model | repository implementations, persistence models, unit of work |
| delivery | HTTP routes, CLI commands, workers that start work | driving adapters |
| wiring | Composition and configuration | composition roots, options |
| infrastructure-shared | Technical services others share (scheduling loop, clock, heartbeat) | utilities used by many modules |
A tissue may have two purposes (name the main one first). If none fits, say `none` and describe it.

## Cell jobs (the job a class does inside its tissue)
`session` (holds the connection to the outside system) · `translator` (turns their shapes into ours or back) ·
`wire-shape` (a record shaped like their page, form or payload) · `store` (reads/writes our tables) ·
`stored-shape` (a record shaped like our table row) · `job` (runs a sync or batch) · `door` (an interface others
call) · `door-implementation` · `check` (decides whether something is allowed or right) · `rule` (business
decision) · `outcome` (result or report shape) · `wiring` · `helper` · `stand-in` (stub).

## How to decide
1. Start from the organ: where does it reach out, what does it store, who calls it? Say in two or three
   sentences what the module is for. Cite waysOut / waysIn entries.
2. For each tissue, name its purpose from its own ways in and out and its cells, not from its folder name.
3. For each cell, give its job in the tissue. Its S3 `kind` stays as it is: the job is a separate field.
   For an `unclassified` cell, you may propose a kind too (the S3 kinds from interpret.md), with evidence.
4. Report conflicts as facts, do not smooth them: a cell whose kind or roles do not fit the tissue's purpose
   (for example a cell that makes business decisions inside a gateway), a cluster that spans tissues (the
   boundary may sit elsewhere), a tissue whose folder name says one thing and whose edges say another.
5. Group cells that work together: if three cells form one translation path (session -> form -> translator),
   say so as a `chain` with the cell names in order.

## Confidence and escalation
`high` / `medium` / `low` as in interpret.md. Escalate (with one short question) when a purpose depends on what
the business means, or when you would have to guess at an edge the packet does not show.

## Output
Write `map/model/tissues.yaml`, one document per packet, in packet order, separated by `---`:
```yaml
id: tissue:Example/Gateway
level: tissue                     # or organ
purpose: [gateway]                # one or two names from the table, or [none]
summary: "Two or three sentences: what this group is for."
evidence: ["waysOut.external: Client -> ext:Client x5", "waysIn: Other module -> IExample x3"]
confidence: high
chains:                           # optional
  - [ExampleClient, ExampleForm, ExampleTranslator]
cells:                            # tissue packets only; every cell, in packet order
  - {id: type:T:Example.Client, job: session, proposed_kind: null, note: null}
conflicts:                        # facts that do not fit; empty list if none
  - "Cluster Example#2 spans this tissue and tissue:Example/Other"
escalate: false
question: null
status: draft
```

## Never
- Never change a cell's S3 kind in place; propose only for `unclassified` cells.
- Never state a call, table or caller the packet does not hold.
- Never recommend a refactor. Describe what is there; conflicts are facts, not advice.
- Never leave a packet or a cell out.
