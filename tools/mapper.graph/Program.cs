// Extractor #5: the unified graph (structure half).
// Every module, layer, type and member gets one stable id and one parent; every relationship
// between them is a typed edge. tools/mapper.model/build.py merges this with the other facts.
//
// Ids:  mod:<Module>  lay:<Module>/<Layer>  type:<doc-id T:...>  mem:<doc-id M:/P:/F:/E:...>  ent:<entry>
// Usage (repo root): dotnet run --project tools/mapper.graph -- . src/Host/Host.csproj
// Writes: map/facts/graph-elements.jsonl, map/facts/graph-relations.jsonl
using Microsoft.Build.Locator;
MSBuildLocator.RegisterDefaults();
var root = Path.GetFullPath(args.Length > 0 ? args[0] : ".");
await Graph.Run(root, Path.Combine(root, args.Length > 1 ? args[1] : "src/Host/Host.csproj"));
