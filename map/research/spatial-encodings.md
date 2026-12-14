# Spatial encodings for the codemap overview

Research report, 2026-12-10. Scope: how to make position, zones, axes, nesting and shape carry meaning in the codemap system view, for the jpsinternal facts (12 modules, ~90 trigger groups from 160 routes + 139 CLI commands + 23 jobs, 12 stores / ~180 tables, 10 outside systems, 22 conveyors, 34 traced use cases).

---

## 1. Framing: which spatial variables exist and what each is good for

**The ranking.** Bertin (Semiology of Graphics, 1967) treats the two planar dimensions (x, y) as the strongest variables. Every other "retinal" variable (size, value, texture, colour, orientation, shape) is weaker, and each one carries only certain kinds of meaning. Munzner (Visualization Analysis and Design, 2014) ranks visual channels by how accurately people read them. Position on a common scale comes first for ordered values. Spatial region (grouping by containment) comes first for categories. Shape and colour hue suit categories but are read more slowly and tell you nothing about order. Tufte's rules point the same way: keep every mark carrying data, and prefer small multiples (several small charts drawn on the same frame) over one tangled chart.

What follows for us, variable by variable:

| Variable | Best at (per the literature) | What it should carry in codemap |
|---|---|---|
| x position | ordered, readable at a glance; people read it left to right as cause, then effect | the causal direction: outside caller, then our system, then outside callee |
| y position | ordered; on a schematic, up and down read as a hierarchy or as "above / below ground" | the kind of thing: time-driven work at the top, business modules in the middle, stores at the bottom |
| region / zone (enclosure) | the strongest category signal (Gestalt: common region) | the role: doors, the clock, stations, gateways, workshops, the ground |
| distance / proximity | "these belong together" | a gateway sits beside the outside system it reaches; workshops sit apart |
| nesting / containment | "is part of" (treemaps, C4 zoom) | class inside module, table inside schema, route inside audience |
| ordering inside a zone | a rank on one axis | modules ordered by when they act in the business flow; stores ordered to sit under their main writer |
| size / width | quantity, but read poorly as an exact number | how many routes a door has, how many tables a store has; never used for meaning that needs precision |
| shape | category, few values (keep it under about 6) | the role glyph: door, clock, station, tank, cloud |
| edge routing | a connection, but edges are the noisiest mark | only for relationships that are sparse and real (conveyors, trigger to module) |
| axes with meaning | Wardley, hive plots: the axis itself is the explanation | x = order of causation, y = layer; both printed as labelled rulers on the sheet |

**Two rules to keep in mind for everything below.**

1. **Do not give one variable two jobs.** Right now an arrow's direction means data direction, and its line style means the relationship type. Both are weak channels, and the direction collides with the reader's default assumption that an arrow points from the one who acts. The fix is to move relationship type into position (which zone the two ends sit in) and to give direction one meaning across the whole sheet.
2. **Dense relationships do not belong in edges.** Module to store access is 12 x 12 with many cells filled. Bertin's reorderable matrix and the DSM literature show that a dense relation reads better as a grid of cells than as a hairball of lines. A matrix also cannot draw a path that does not exist: a cell is either filled or empty.

---

## 2. Ideas

### Idea 1. Inside / outside frame (hexagonal plant)

**Prior art.** Cockburn's Hexagonal Architecture (ports and adapters) puts the actors that drive the application on the left and the systems it drives on the right, with the application in the middle ([Wikipedia](https://en.wikipedia.org/wiki/Hexagonal_architecture_(software)), [Cockburn's book draft](https://alistaircockburn.com/code%20hexarch%20book%20v0.9a.pdf), [Garrido's explainer](https://jmgarridopaz.github.io/content/hexagonalarchitecture)). The C4 System Context diagram draws the system as one box, with the people who use it and the external systems it uses arranged around it ([c4model.com](https://c4model.com/diagrams/system-context), [notation guide](https://c4model.com/diagrams/notation)).

**Placement.**
- Left wall: everything that calls us. Web audiences (public site, customer portal, office staff, ...), the CLI operator door, inbound webhooks if any.
- Centre: the 12 modules inside one big frame labelled "jpsinternal".
- Right wall: everything we call. ION, ionservice, qboservice/QuickBooks, email, SMS, Google, card vault, Airtable.
- The 4 gateways (Ion, IonService, Qbo, Comms) sit on the right edge of the frame, each touching the outside system it reaches. They look like valves in the wall.

**What it makes distinct.** "Comes in" against "goes out" becomes a matter of which side of the frame the line crosses. You no longer need an arrowhead to tell them apart.

**For our numbers.** About 90 door groups is too many for one wall. Group them into about 8 audiences on the wall (Idea 6), each expandable. The 10 outside systems fit easily on the right.

**Reads, writes, direction.** Not involved here, since stores live in Idea 2. Every edge crossing the left wall is "this door calls this module". Every edge crossing the right wall is "this gateway calls this system". Arrows point the way the call goes, which is also the way the reader expects.

**Strengths.** This is the single most familiar convention in the architecture literature. It also matches the factory metaphor: the receiving dock on the left, the shipping dock on the right.

**Failure modes.** Some systems both call us and are called by us (an email provider with bounce webhooks, ION if it ever posts back). Draw such a system once, on the right, and route its inbound door around to the left wall with a marked "return" door. Do not duplicate the node.

**Build.** Easy. These are fixed zones in D3. ELK is only needed inside the centre (ELK partitioning, or `layerConstraint FIRST/LAST`: [ELK docs](https://eclipse.dev/elk/reference/options/org-eclipse-elk-layered-layering-layerConstraint.html), [constraining the model](https://eclipse.dev/elk/blog/posts/2023/23-01-09-constraining-the-model.html)).

**Missing facts.** Whether each outside system ever calls in (webhooks). The route table probably shows this if the webhook routes are tagged by caller.

### Idea 2. Stores as the ground (tank farm along the bottom)

**Prior art.** P&ID and process flow drawings put vessels and tanks low on the sheet, with process flow running left to right above them ([P&ID layout guide](https://www.edrawsoft.com/layout-of-pid.html), [block and process flow diagrams](https://www.informit.com/articles/article.aspx?p=1915161&seqNum=3)). The layer cake stack diagram puts persistence at the bottom. Gane-Sarson and Yourdon-DeMarco DFDs give data stores their own open-ended shape, separate from processes and external entities ([DFD overview](https://en.wikipedia.org/wiki/Data-flow_diagram), [symbol conventions](https://www.lucidchart.com/pages/data-flow-diagram/data-flow-diagram-symbols)).

**Placement.** A ground band across the full width under the modules. It holds 12 tanks, one per Postgres schema. Tank width is proportional to table count, so the 180 tables become 12 widths. Each tank sits as close as possible under the module that writes it most (the owner). The mirror schemas (`qbo`, `ion`) sit at the right end of the ground, under their gateways, because they are copies of the outside world.

**What it makes distinct.** Stores against everything else, by y alone. "Above ground" is behaviour; "below ground" is state. That matches his organism and factory metaphors: the tanks are where material sits between machines.

**For our numbers.** 12 tanks across about 1600 px is about 130 px each. That is fine.

**Reads, writes, direction.** See Idea 3. The ground band is what makes the matrix possible.

**Strengths.** The answer to "which module sits on which store" becomes vertical adjacency.

**Failure modes.** A schema written by several modules can sit under only one of them. The matrix in Idea 3 handles the rest without lines.

**Build.** Easy. One D3 row, ordered by a small solver (each store goes under the median x of its writers).

**Missing facts.** None.

### Idea 3. The access matrix as the foundation (CRUD grid instead of store edges)

**Prior art.** The CRUD matrix from structured analysis (processes against entities, each cell holding C, R, U or D: [DePaul IS315](https://condor.depaul.edu/jbernste/is315_CRUDmatrix.htm), [Sybase PowerDesigner](https://infocenter.sybase.com/help/topic/com.sybase.infocenter.dc38088.1600/doc/html/rad1232025833222.html)). The Dependency Structure Matrix as used by Lattix and by Sangal et al., OOPSLA 2005 ([paper](https://groups.csail.mit.edu/sdg/pubs/2005/oopsla05-dsm.pdf), [Lattix docs](https://docs.lattix.com/lattix/userGuide/Working_with_the_Dependency_Structure_Matrix_DSM.html)). Bertin's reorderable matrix.

**Placement.** The module columns of the centre band continue downward as grid columns. Each store is a row of the grid, with its tank label at the left end. The cell at (module column, store row) is the access. The modules in the middle band are the column headers, so the eye drops straight down from a module to see every store it touches. There are no lines at all between modules and stores.

**Cell glyphs.** Use one shape per meaning, with redundant fill:
- **W**, writes via SQL: a solid block filling the cell, a downward notch at the top ("pours in").
- **R**, reads via SQL: a hollow cell with an upward notch ("draws out").
- **RW**: a block split into a solid half and a hollow half.
- **M**, mapped through the ORM with direction unknown: a hatched cell marked "?". Hatching is the conventional sign for "inferred / not measured". It shows that something is there without claiming a direction.
- **Owner** (the module that holds the schema's migrations or entity mapping, if known): a thick border on that cell.

**What it makes distinct.** Read, write and unknown get three different fills in the same place. Today's problem, where reads look like writes because all of them are lines, goes away. The arrow-direction problem cannot arise, because there are no arrows.

**For our numbers.** 12 x 12 = 144 cells, at roughly 40 x 22 px each. Small. Hover on a cell to list the tables, split into read tables and write tables. Clicking a row heading expands that store into its tables (rows within the row), which gives the table-level CRUD matrix.

**Strengths.** It is exact, it is dense, and it shows shared stores at a glance: a row with several solid cells is a store written by several modules, which is exactly the coupling worth noticing. Sorting the rows so the solid cells fall near the diagonal puts "who owns what" on the diagonal, the way a DSM does.

**Failure modes.** It is a table, not a picture, and some readers will not trace the columns. Mitigate this with column hover highlighting and a faint vertical guide line from each module down through its column.

**Build.** Easy in pure D3, without ELK. This needs the module x positions to be fixed (Idea 10's ordering) so the columns line up.

**Missing facts.** The ORM direction. If the extractor can find `SaveChanges` / `Add` / `Update` calls against a DbSet on the call path, an M cell can be upgraded to W or R. Until then, "?" is the honest answer.

### Idea 4. The clock rail (time-driven work in its own top band)

**Prior art.** In relay ladder diagrams, each "rung" is one rule hung between two power rails, and you read rungs top to bottom ([Kuphaldt, Ladder Diagrams](https://workforce.libretexts.org/Bookshelves/Electronics_Technology/Electric_Circuits_IV_-_Digital_Circuitry_(Kuphaldt)/06%3A_Ladder_Logic/6.01%3A_Ladder_Diagrams), [ladder logic](https://en.wikipedia.org/wiki/Ladder_logic)). In a lean value stream map, the information and control flow (the schedule, the production control) runs across the top, the material flow runs across the middle, and a timeline runs along the bottom ([LEI lexicon](https://www.lean.org/lexicon/value-stream-mapping), [Wikipedia](https://en.wikipedia.org/wiki/Value-stream_mapping)). In BPMN, timer start events have their own clock symbol.

**Placement.** A band across the top of the frame titled "Clock (Hosting)". The Hosting module is not drawn as a box among the stations; it *is* this band. The 23 jobs hang from it as rungs: each job is a small clock glyph placed directly above the module it invokes, with a short vertical drop line into that module. Cadence is written on the glyph ("2m", "30m", "05:00 ET") and the glyph's ring shows frequency (a full ring for every-few-minutes, a single tick for daily).

**What it makes distinct.** Who acts on demand (doors on the left) against who acts by time (the rail on top). Lines into a module from the left are always a person or system calling us. Lines from above are always the clock. You never need a legend for that.

**For our numbers.** 23 jobs spread over about 8 target modules, so about 3 per module column. They stack as a short vertical list above each module.

**Reads, writes, direction.** The drop line points down: the clock acts on the module. What the job then does to the stores shows in that module's matrix column. In the lineage view (Idea 9), the job's own write set is highlighted.

**Strengths.** "The internal mechanisms that change the stores" now have a place you can point at. Down the top band you read "what the system does without anyone asking".

**Failure modes.** A job that crosses several modules drops into only the first one, which is correct, since that is the call. Its onward reach is a conveyor (Idea 5) or a use-case trace (Idea 8). Never draw a direct line from a job to a module it reaches only indirectly.

**Build.** Easy. D3 places the glyphs from the module x positions.

**Missing facts.** None. We already have jobs with their timings and target entry points.

### Idea 5. Conveyors as a backplane, with the registry as a bus

**Prior art.** Electrical schematics draw a shared supply as one horizontal bus line that components tap into, not as a separate wire from each component to the source. Metro maps draw a trunk line that many stations sit on ([Nollenburg and Wolff, automated metro maps](https://i11www.iti.kit.edu/extra/publications/nw-dlhqm-10.pdf)). Backstage's system model separates Components from the APIs they provide and consume ([Backstage system model](https://backstage.io/docs/features/software-catalog/system-model)).

**Placement.**
- **Accounts as a bus.** Accounts, the registry that everyone reads, is drawn as a thin horizontal bar spanning the full width of the station band, just above the ground. Every module that consumes Accounts' port has a short tap (a T junction) down to the bar. This replaces up to 11 long edges with 11 short stubs and makes "everyone reads the registry" visible as a shape.
- **Host as the backplane.** Host, the composition root, is not a box. Its adapters are the conveyors. Draw each conveyor as an edge between two stations routed along a channel in the station band, and mark the midpoint with a small adapter glyph labelled with the adapter class. Hover on the glyph says "wired in Host". That is what a backplane is: the board the cards plug into.
- **Direction.** Every conveyor arrow points from the module that owns the port (the one that asks) to the module that serves it, because that is who acts. Push or pull is marked by chevrons along the line. Push: solid chevrons pointing along the arrow ("I hand you this"). Pull: hollow chevrons pointing back toward the owner ("I fetch this from you"). Types that cross go on a hover label, not on the line.

**What it makes distinct.** Calling a module (conveyor), reading the registry (bus tap) and touching a store (matrix cell) are now three different marks in three different places.

**For our numbers.** 22 conveyors, of which some go to Accounts and become taps. The rest, perhaps 12 to 15, are real edges among 8 to 10 boxes, which is manageable with ELK orthogonal routing.

**Strengths.** The busiest relationship (everyone reads Accounts) is turned into the quietest shape.

**Failure modes.** If Accounts also pushes to someone, draw that one as an ordinary conveyor, not a bus tap. The bus is only for "served by Accounts". Make sure every tap corresponds to a real port; that is a check you can automate, not a picture.

**Build.** Moderate. ELK handles the station band with Accounts excluded; the bus and the taps are drawn in D3 afterwards from the module x positions.

**Missing facts.** None. Conveyors with owner, server, direction and types already exist.

### Idea 6. The door wall (audiences as stacked doors, widths as volume)

**Prior art.** Sankey and alluvial diagrams encode volume as band width and keep the order of the bands. Holten's hierarchical edge bundling routes many edges through the hierarchy so that edges sharing a parent run together ([Holten 2006](https://research.tue.nl/nl/publications/hierarchical-edge-bundles-visualization-of-adjacency-relations-in/), [PDF](https://www.cg.tuwien.ac.at/courses/InfoVis/HallOfFame/2007/Grasberger/InfoVis2006%20Hierarchical%20Edge%20Bundles%20-%20Visualization%20of%20Adjacency%20Relations%20in%20Hierarchical%20Data%20%5BDanny%20Holten%5D.pdf)). Kiali's service graph groups traffic sources and sets edge thickness by request volume ([Kiali topology](https://v2-24.kiali.io/docs/features/topology)).

**Placement.** The left wall is a vertical stack of doors. Each door is an audience: Public website, Customer portal, Office staff, Field tech, Admin, Webhooks, and the Operator CLI at the bottom (a different shape: a terminal prompt glyph, because a person at a shell is a different kind of caller from a browser). Door height is proportional to route or command count. Door order runs from outside to inside, top to bottom: anonymous public, then customers, then staff, then operators. So vertical position on the wall carries "how trusted the caller is".

From each door, one band goes to each module it reaches. The band's width is the number of routes. Bands are bundled: they leave the door together and split near the target. A door never draws an edge for each route.

**What it makes distinct.** Who comes in and where they land. The "which doors lead to which modules" question is answered by a band chart.

**For our numbers.** About 8 doors with perhaps 25 door-to-module bands in total. Expanding a door replaces it with its route prefixes (the ~90 trigger groups) on a drill sheet.

**Reads, writes, direction.** Bands flow left to right: the caller acts.

**Strengths.** It shows where the attack surface and load come from, in one glance.

**Failure modes.** Band width is easily misread as traffic rather than code surface. Label the legend "routes", not "requests".

**Build.** Moderate. A d3-sankey-style link path from door y to module port y. Bundling can be faked by giving all bands from one door the same control point.

**Missing facts.** The audience mapping is a hand-maintained prefix table, or it is derived from auth policy attributes. The latter is better if the extractor can read `[Authorize(Policy=...)]`.

### Idea 7. Conveyor DSM (drill view for module coupling)

**Prior art.** DSM for software architecture: modules listed in the same order down the rows and across the columns, with marks below the diagonal meaning "a lower layer is used by a higher one", which is fine, and marks above it meaning a dependency runs against the layering ([Sangal et al.](https://groups.csail.mit.edu/sdg/pubs/2005/oopsla05-dsm.pdf), [DZone overview](https://dzone.com/articles/dependency-structure-matrix-for-software-architect)).

**Placement.** A 12 x 12 grid with modules in the overview order. The cell (row = owner, col = server) holds the conveyor. Push cells are solid, pull cells hollow, and the cell tooltip lists the crossing types. Gateways go at the bottom right, workshops in a separate block, Accounts last (served by everyone).

**What it makes distinct.** Layering violations and cycles. An off-diagonal mark above the line is a reverse dependency, visible without tracing anything.

**For our numbers.** 22 marks in 144 cells. Sparse and readable.

**Strengths.** Exact, scales to hundreds of modules, and it is the classic check for the boundary rules already in `contexts.yaml`.

**Failure modes.** Unintuitive for a first-time reader. It is a drill view, not the overview.

**Build.** Easy, pure D3.

**Missing facts.** None.

### Idea 8. Use cases as metro lines through the plant

**Prior art.** Harry Beck's London Underground map traded geography for topology: straight lines at 45 and 90 degrees, even station spacing, every line in its own colour. Automated layout methods for the same style exist ([Nollenburg and Wolff](https://i11www.iti.kit.edu/extra/publications/nw-dlhqm-10.pdf), [octilinear maps](https://ad-publications.informatik.uni-freiburg.de/EuroVis%20octi-maps.pdf)). IcePanel's "flows" overlay a numbered sequence of steps on an existing static diagram ([IcePanel diagramming](https://docs.icepanel.io/core-features/diagramming), [zoomable diagrams](https://icepanel.io/blog/how-to-create-interactive-zoomable-software-architecture-diagrams)).

**Placement.** Keep the overview fixed (Ideas 1 to 5). Selecting a use case draws its line over the top: it starts at its door (or clock glyph), visits each module it reaches in traced order, drops into the matrix cells it actually touched (the cell lights up and the line ends there with a W or R marker), and exits through a gateway to an outside system. Each hop is numbered. Several use cases can be selected at once, each in its own colour, and where they share a segment the lines run side by side in parallel the way metro lines share track.

**What it makes distinct.** A path is drawn only when the trace says that hop happened. A line goes from module A to module B only through a real conveyor, never directly; to a store only at a cell the trace confirms. The overview itself draws no paths at all. This is how the "no invented paths" rule is enforced: paths exist only on demand, and only from traces.

**For our numbers.** 34 lines. Show at most 3 to 5 at once.

**Strengths.** Answers "what happens when the office clicks X" without a separate sheet, and keeps the reader's map stable (Tufte's constancy of frame; the same principle as small multiples).

**Failure modes.** Drawing all 34 at once makes spaghetti. Cap the selection and offer a list.

**Build.** Moderate. The route is a polyline through known anchor points: door port, module centre, conveyor glyph, matrix cell, gateway port. That avoids running ELK again on each selection.

**Missing facts.** None, given the use-case traces. Branching (if/else in a trace) needs a convention: draw the branches as a fork with dashed alternatives.

### Idea 9. Lineage loop: clock writes, door reads (job and dataset bipartite)

**Prior art.** OpenLineage and Marquez model lineage as a bipartite graph of jobs and datasets: a job run consumes input datasets and produces output datasets ([OpenLineage docs](https://openlineage.io/docs/), [repo](https://github.com/OpenLineage/OpenLineage), [Marquez](https://raw.githubusercontent.com/MarquezProject/marquez/main/README.md)). dbt docs show model lineage left to right, from sources to exposures. Datadog's data lineage view links pipelines and tables ([Datadog blog](https://www.datadoghq.com/blog/data-lineage/)).

**Placement.** A drill sheet in three columns. On the left, writers: the 23 scheduled jobs plus the routes and commands that write. In the middle, the tables they write, grouped by schema. On the right, readers: the routes that read those tables, grouped by door. Each edge means "this trigger's trace writes this table" (left) or "this trigger's trace reads this table" (right). Selecting a table shows its full loop: which clock jobs fill it, and which customer or office screens show it.

**What it makes distinct.** This is the "internal mechanisms change the stores, which change what callers get" picture that the person asked for, built only from per-trigger read and write sets. It never draws a job "calling" a route, because it does not.

**For our numbers.** Perhaps 40 writers, 60 to 100 tables, 80 readers. Too dense for one sheet. Filter it to one schema at a time, or one job at a time.

**Strengths.** It makes the system's indirect coupling (through tables, not calls) visible. Nothing else in the current sheets does that.

**Failure modes.** ORM-mapped access with unknown direction pollutes both sides. Show M edges hatched and allow hiding them.

**Build.** Moderate. ELK layered with 3 partitions, which is exactly what ELK is good at.

**Missing facts.** Per-trigger table read and write sets. These come from the use-case traces only for the 34 traced use cases. To cover all 322 triggers, the trace must run from every entry point, or this view must say "traced triggers only".

### Idea 10. Order along x by business flow (Leads, Operations, Billing)

**Prior art.** Value stream maps put processes left to right in the order material moves through them ([LEI](https://www.lean.org/lexicon/value-stream-mapping)). Wardley maps give both axes a meaning, visibility to the user and evolution, so that position alone says something ([Wardley map](https://en.wikipedia.org/wiki/Wardley_map)). A sequence of business stages is an ordered value, and position is the right channel for it (Munzner).

**Placement.** Inside the station band, the three stations go left to right in business order: Leads (a customer arrives), Operations (the pool is serviced), Billing (the visit is charged). The workshops (Support, Dosing) go in a separate "side room" enclosure at the lower left of the band, set apart to say "self-contained". Gateways stay on the right wall (Idea 1). Accounts is the bus (Idea 5). Hosting is the clock rail (Idea 4). Host is the backplane (Idea 5). So only 5 boxes are free-standing in the middle, and their order is fixed by meaning, not by an algorithm.

**What it makes distinct.** Reading left to right tells the business story: lead, service, bill. Conveyors that run backwards (Billing calling Leads) show up as right-to-left edges, which is worth noticing.

**For our numbers.** Trivial: 3 + 2 boxes.

**Strengths.** Stable. The layout does not jump between runs of the extractor, and the person can learn where things are.

**Failure modes.** A module whose role is unclear has to be placed by hand. Keep a `placement:` override in decisions.yaml.

**Build.** Easy. It is fixed coordinates; ELK is used only for edge routing (fixed node positions with `org.eclipse.elk.layered` interactive mode, or route with libavoid-style orthogonal routing in D3).

**Missing facts.** The business order of stations. Add it as a stated fact in decisions.yaml, not inferred.

### Idea 11. Districts for the inside of a module (software city, drill view)

**Prior art.** CodeCity (Wettel and Lanza) draws packages as districts and classes as buildings, with metrics as height and footprint; a controlled experiment found it helped with comprehension tasks ([VISSOFT 2007](https://www.si.usi.ch/assets/publications/conf/vissoft/vissoft2007/WettelL07.pdf), [ICSE 2011 experiment](https://www.inf.unibz.it/~rrobbes/p/ICSE2011-codecity.pdf)). CodeCharta and software maps (treemaps with metrics as height and colour) carry the idea to the web ([CodeCharta](https://maibornwolff.github.io/codecharta/docs/visualization), [software map](https://en.wikipedia.org/wiki/Software_map)).

**Placement.** On a module's own sheet, a 2D treemap (no 3D needed) split into concentric zones like an onion: aggregates and entities in the core, value objects next to them, application services in a ring around them, ports on the inner edge of the ring, adapters on the outer edge, touching the side where they connect (driving adapters on the left, driven on the right, matching Idea 1). Block area is lines of code or member count. Shape or texture shows the architectural kind.

**What it makes distinct.** Domain against application against infrastructure, by ring. That makes the DDD layering from his DDD environment project visible inside each module.

**For our numbers.** Classes per module, probably 20 to 150. It fits.

**Strengths.** It replaces the current lane view of every class with something that has a shape.

**Failure modes.** Treemaps hide edges. Class-to-class calls need a hover overlay or bundled edges (Holten).

**Build.** Moderate. Use d3-hierarchy treemap per ring, or `d3.pack` for rings.

**Missing facts.** None. Kinds already exist.

### Idea 12. Hive plot as an audit view (axes, not layout)

**Prior art.** Krzywinski's hive plots place nodes on radial axes by rule, never by force layout, so the same data always gives the same picture and the picture can be compared ([Hive Plots](https://mk.bcgsc.ca/linnet), [HiveR vignette](https://www.vps.fmvz.usp.br:443/CRAN/web/packages/HiveR/vignettes/HiveR.pdf)).

**Placement.** Three axes: triggers (sorted by door), modules (sorted by flow order), stores and outside systems (stores near the centre, outside systems at the tip). Edge colour gives the type (call, conveyor, write, read, ORM).

**What it makes distinct.** Each relationship type occupies its own sector between two axes, so types cannot visually blur.

**For our numbers.** Workable, but 322 triggers on one axis is crowded. Use trigger groups.

**Strengths.** Rule-based and comparable between versions of the code. Good for "what changed".

**Failure modes.** Abstract; it does not fit his physical metaphors. Audit or diff view only.

**Build.** Easy in D3 (radial lines and curved links).

**Missing facts.** None.

---

## 3. Recommendation

### Primary overview: "the plant floor"

One sheet, read like a factory drawing. Every zone, axis and symbol has one meaning.

**Axes (printed on the sheet as faint rulers with labels).**
- **x = causation:** "who calls" on the left, "us" in the middle, "who we call" on the right.
- **y = layer:** "time" at the top, "work" in the middle, "state" at the bottom.

**Zones, top to bottom and left to right.**

| Zone | Position | Contents | Shape |
|---|---|---|---|
| Clock rail | top band, full width of the frame | the 23 jobs as clock glyphs, each directly above the module it invokes; the cadence label on the glyph | clock circle; frequency ring |
| Door wall | left wall, outside the frame | about 8 audience doors stacked by trust (public at the top, operator CLI at the bottom); height = route count | door (web), prompt (CLI) |
| Station floor | centre band | Leads, Operations, Billing in business order left to right; the Support and Dosing workshops in an enclosed side room at the lower left | rounded box with role tag |
| Gateway wall | right edge of the frame, in the wall | Ion, IonService, Qbo, Comms, each level with its outside system | valve / notch shape set into the frame line |
| Outside | right, outside the frame | the 10 outside systems, grouped: ION family, QuickBooks, messaging (email, SMS), others | cloud / external box (C4 grey) |
| Registry bus | thin bar just below the station floor | Accounts | horizontal bar with T taps |
| Ground | bottom band | 12 tanks (schemas), width by table count; mirrors (`qbo`, `ion`) at the right under their gateways | tank, open-ended per DFD |
| Access grid | between the ground and the stations, columns aligned to the module x positions | W / R / RW / M cells | solid / hollow / split / hatched "?" |

Hosting has no box: it is the clock rail. Host has no box: it is the backplane, shown by the adapter glyphs on the conveyors and a frame label "wired by Host".

**Ordering rules.**
1. Stations: by stated business order (a new `placement.order` fact in decisions.yaml).
2. Gateways: vertically, in the order of the stations that use them most, to keep their lines short.
3. Doors: by trust level, then by route count.
4. Tanks: under the median x of their writers; mirrors at the far right; ties broken by table count.
5. Jobs: under the clock rail, above their target module, sorted by frequency (most frequent on top).

**Edge rules.** There are exactly four kinds of line, and each lives in its own place.
1. **Door to module (left side):** a band, width = route count, arrowhead toward the module. Meaning: "these routes enter here".
2. **Clock to module (top):** a short vertical drop. Meaning: "this job starts here".
3. **Module to module (centre):** a conveyor. The arrow runs from the port owner to the server; push is solid chevrons, pull is hollow chevrons pointing back; the adapter glyph sits at the midpoint. A conveyor to Accounts becomes a bus tap.
4. **Gateway to outside (right side):** a short arrow out through the wall.

Module to store is **never** a line. It is a cell in the access grid.

Arrowheads always mean "who acts" (calls, starts, owns the port). Data direction is never shown by an arrowhead. It is shown by the cell glyph (pour in or draw out) and by the push/pull chevrons.

**Faithfulness.** The overview draws only direct, extracted relations: the route maps to a handler in this module, the job invokes this module, the port is served by this adapter, the SQL touches this schema. It draws no multi-hop paths. Paths appear only in the metro overlay (Idea 8), and only along traced hops.

**Rough size.** About 1800 x 1100 px. Clock rail 120 px; stations 380 px; bus 20 px; grid 12 rows x 22 px = 264 px; tank labels 80 px.

### Drill views (in order of value)

1. **Metro overlay (Idea 8)** on the plant floor: pick 1 to 5 use cases. This replaces most of the per-use-case trace sheets, because the trace now happens on the familiar map.
2. **Lineage loop (Idea 9)** for one schema or one job: "what fills this table and who sees it". This is the clock-changes-what-callers-get view.
3. **Door detail (Idea 6, expanded):** one audience exploded into its route prefixes and routes, with bands to modules.
4. **Module sheet (Idea 11):** onion treemap of classes by kind, driving adapters left, driven right, with the module's own access-grid column expanded into tables.
5. **Conveyor DSM (Idea 7)** and **hive plot (Idea 12)** as audit views for boundary checks and version diffs.

### What to stop doing

- **Stop drawing module to store relationships as edges.** That is the source of the "reads look like writes" problem and most of the clutter.
- **Stop using arrow direction for data direction.** Readers take an arrow as "who acts". Switch to that meaning everywhere and carry data direction in glyphs.
- **Stop letting ELK choose where the major pieces go.** ELK's layered algorithm optimises crossings, not meaning, which is why the context sheet came out as a tall three-column list. Fix the zone positions by rule, and use ELK only for routing inside the station floor and for the 3-partition lineage sheet.
- **Stop drawing Hosting, Host and Accounts as ordinary boxes.** They are a rail, a backplane and a bus. Drawing them as peers of the stations is what makes the middle tangled.
- **Stop using line style as the only distinction between relationship types.** Position (which zone the line lives in) now carries the type, and style only reinforces it.
- **Retire the separate production-line sheet and the all-classes lane view** once the plant floor and the onion module sheets exist. They are partial versions of the same ideas.

### Facts to add to the extractor or decisions.yaml

- `placement.order` for the stations (stated by Carter, not inferred).
- An audience and trust level for each route prefix (or derive them from authorization policies).
- ORM direction from EF Core call sites, to upgrade M cells to W or R.
- Whether each outside system calls in (webhooks), for a return door.
- Per-trigger table read and write sets for all triggers, not only the 34 traced use cases, if the lineage loop is to be complete.

---

## 4. Sources

Foundations
- Bertin, visual variables: https://en.wikipedia.org/wiki/Visual_variable ; sample chapter https://www.esri.com/content/dam/esrisites/en-us/esri-press/pdfs/semiology-graphics-diagrams-networks-maps-sample-chapter.pdf
- Munzner, marks and channels: https://www.cs.ubc.ca/~tmm/courses/547-20/slides/marks.pdf ; https://cs.ubc.ca/~tmm/talks/vad/VAD-marks.pdf
- Tufte (small multiples, data-ink): The Visual Display of Quantitative Information, 1983; Envisioning Information, 1990 (books, no URL)

Architecture notations
- C4 model: https://c4model.com/ ; https://c4model.com/diagrams/system-context ; https://c4model.com/diagrams/notation
- Hexagonal architecture: https://en.wikipedia.org/wiki/Hexagonal_architecture_(software) ; https://alistaircockburn.com/code%20hexarch%20book%20v0.9a.pdf ; https://jmgarridopaz.github.io/content/hexagonalarchitecture
- Data flow diagrams: https://en.wikipedia.org/wiki/Data-flow_diagram ; https://www.lucidchart.com/pages/data-flow-diagram/data-flow-diagram-symbols
- IcePanel: https://docs.icepanel.io/core-features/diagramming ; https://icepanel.io/blog/how-to-create-interactive-zoomable-software-architecture-diagrams
- Backstage system model: https://backstage.io/docs/features/software-catalog/system-model

Software visualization
- CodeCity: https://www.si.usi.ch/assets/publications/conf/vissoft/vissoft2007/WettelL07.pdf ; https://www.inf.unibz.it/~rrobbes/p/ICSE2011-codecity.pdf
- CodeCharta: https://maibornwolff.github.io/codecharta/docs/visualization ; software maps https://en.wikipedia.org/wiki/Software_map
- Hierarchical edge bundling: https://research.tue.nl/nl/publications/hierarchical-edge-bundles-visualization-of-adjacency-relations-in/
- DSM: https://groups.csail.mit.edu/sdg/pubs/2005/oopsla05-dsm.pdf ; https://docs.lattix.com/lattix/userGuide/Working_with_the_Dependency_Structure_Matrix_DSM.html
- Hive plots: https://mk.bcgsc.ca/linnet
- Kiali topology: https://v2-24.kiali.io/docs/features/topology

Data lineage
- OpenLineage: https://openlineage.io/docs/ ; https://github.com/OpenLineage/OpenLineage
- Marquez: https://raw.githubusercontent.com/MarquezProject/marquez/main/README.md
- Datadog data lineage: https://www.datadoghq.com/blog/data-lineage/

Other fields
- Ladder diagrams: https://workforce.libretexts.org/Bookshelves/Electronics_Technology/Electric_Circuits_IV_-_Digital_Circuitry_(Kuphaldt)/06%3A_Ladder_Logic/6.01%3A_Ladder_Diagrams ; https://en.wikipedia.org/wiki/Ladder_logic
- P&ID and process flow layout: https://www.edrawsoft.com/layout-of-pid.html ; https://www.informit.com/articles/article.aspx?p=1915161&seqNum=3
- Metro map layout: https://i11www.iti.kit.edu/extra/publications/nw-dlhqm-10.pdf ; https://ad-publications.informatik.uni-freiburg.de/EuroVis%20octi-maps.pdf
- Value stream mapping: https://www.lean.org/lexicon/value-stream-mapping ; https://en.wikipedia.org/wiki/Value-stream_mapping
- Wardley maps: https://en.wikipedia.org/wiki/Wardley_map
- CRUD matrix: https://condor.depaul.edu/jbernste/is315_CRUDmatrix.htm

Layout engine
- ELK layer constraints and partitioning: https://eclipse.dev/elk/reference/options/org-eclipse-elk-layered-layering-layerConstraint.html ; https://eclipse.dev/elk/blog/posts/2023/23-01-09-constraining-the-model.html
