// Extractor #2: row <-> domain links.
// A link is evidence that a method converts between a persisted Row type (from extractor #1)
// and a Domain type (declared under a /Domain/ folder):
//   load:  the method creates a Domain type while it handles a Row type
//   save:  the method creates a Row type while it handles a Domain type
// "Creates" = `new T(...)`, target-typed `new(...)` or a call whose return type is T.
// "Handles" = the type appears as a parameter, local, or expression type in the same method.
//
// Usage (repo root):  dotnet run --project tools/mapper.links -- . src/Host/Host.csproj
// Needs: map/facts/persisted-types.jsonl
// Writes: map/facts/type-links.jsonl, map/derived/row-domain-map.jsonl

using Microsoft.Build.Locator;

MSBuildLocator.RegisterDefaults();   // must run before any MSBuild type is touched
await Links.Run(args);

static class Links
{
    public static async Task Run(string[] args)
    {
        var root = Path.GetFullPath(args.Length > 0 ? args[0] : ".");
        var entry = Path.Combine(root, args.Length > 1 ? args[1] : "src/Host/Host.csproj");
        await Extractor.Run(root, entry);
    }
}
