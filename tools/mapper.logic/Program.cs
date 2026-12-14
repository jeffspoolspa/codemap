// Extractor #3: logic census.
// Finds every statement that is business logic, wherever it lives, using the compiler's resolved symbols.
//   decision     if / switch / ternary / LINQ predicate whose condition reads business data
//   calculation  arithmetic or aggregate (Sum, Round, ...) over business data
//   write        assignment / ++ / -- to a field of a business type
//   init         object-initializer assignment to a business type (usually mapping code)
//   bulk-update  EF ExecuteUpdate/ExecuteDelete (state change that bypasses entities)
//   sql          raw SQL (static text captured, runtime-built SQL flagged "dynamic")
//   blind-spot   reflection / deserialization into business types (logic the census cannot see through)
// "Business data" = a property or field declared on a Row type (map/facts/persisted-types.jsonl)
// or on a type under a /Domain/ folder.
//
// Usage (repo root):  dotnet run --project tools/mapper.logic -- . src/Host/Host.csproj
// Writes: map/facts/logic-sites.jsonl, map/derived/logic-by-layer.csv, map/derived/field-writers.jsonl

using Microsoft.Build.Locator;

MSBuildLocator.RegisterDefaults();
var root = Path.GetFullPath(args.Length > 0 ? args[0] : ".");
var entry = Path.Combine(root, args.Length > 1 ? args[1] : "src/Host/Host.csproj");
await Census.Run(root, entry);
