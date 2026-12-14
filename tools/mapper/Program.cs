// Extractor #1: persisted types.
// Facts come from EF Core's own model, never from parsing or guessing.
// No database connection is opened: building the model only needs the provider.
//
// Usage (from repo root):  dotnet run --project tools/mapper -- .
// Output:  map/facts/persisted-types.jsonl   (one line per mapped type)
//          map/facts/extract-errors.jsonl     (contexts that could not be built)
//          map/derived/entity-candidates.jsonl (deterministic classification + reasons)

using System.Reflection;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Metadata;

var repoRoot = Path.GetFullPath(args.Length > 0 ? args[0] : ".");
var factsDir = Path.Combine(repoRoot, "map", "facts");
var derivedDir = Path.Combine(repoRoot, "map", "derived");
Directory.CreateDirectory(factsDir);
Directory.CreateDirectory(derivedDir);

var json = new JsonSerializerOptions { WriteIndented = false };

// 1. Load every first-party assembly sitting next to this exe.
string[] skipPrefixes = ["Microsoft.", "System.", "Npgsql", "Newtonsoft", "Humanizer", "Azure.", "Mono.", "netstandard", "Mapper"];
foreach (var dll in Directory.GetFiles(AppContext.BaseDirectory, "*.dll"))
{
    var name = Path.GetFileNameWithoutExtension(dll);
    if (skipPrefixes.Any(p => name.StartsWith(p, StringComparison.OrdinalIgnoreCase))) continue;
    try { Assembly.LoadFrom(dll); } catch { /* not loadable: not ours */ }
}

// 2. Find every concrete DbContext subclass (internal ones included).
var contextTypes = AppDomain.CurrentDomain.GetAssemblies()
    .Where(a => !skipPrefixes.Any(p => (a.GetName().Name ?? "").StartsWith(p, StringComparison.OrdinalIgnoreCase)))
    .SelectMany(a => { try { return a.GetTypes(); } catch (ReflectionTypeLoadException e) { return e.Types.OfType<Type>(); } })
    .Where(t => t is { IsAbstract: false, IsClass: true } && typeof(DbContext).IsAssignableFrom(t))
    .Distinct()
    .OrderBy(t => t.FullName, StringComparer.Ordinal)
    .ToList();

var facts = new List<object>();
var candidates = new List<object>();
var errors = new List<object>();
var kindCounts = new SortedDictionary<string, int>(StringComparer.Ordinal);
var ambiguousCount = 0;

foreach (var ctxType in contextTypes)
{
    try
    {
        // 3. Build options the way the app does: UseNpgsql with a dummy connection string.
        var builder = (DbContextOptionsBuilder)Activator.CreateInstance(
            typeof(DbContextOptionsBuilder<>).MakeGenericType(ctxType))!;
        builder.UseNpgsql("Host=unused;Database=unused");

        var ctor = ctxType.GetConstructors(BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance)
            .FirstOrDefault(c => c.GetParameters() is [var p] && typeof(DbContextOptions).IsAssignableFrom(p.ParameterType))
            ?? throw new InvalidOperationException("no (DbContextOptions) constructor");

        using var ctx = (DbContext)ctor.Invoke([builder.Options]);
        // Design-time model keeps every annotation (table, schema, column names).
        IModel model = ctx.GetService<IDesignTimeModel>().Model;

        foreach (var et in model.GetEntityTypes().OrderBy(e => e.Name, StringComparer.Ordinal))
        {
            var pk = et.FindPrimaryKey();
            var fks = et.GetForeignKeys().ToList();
            var ownership = et.FindOwnership();

            var fact = new
            {
                id = $"pt:{ctxType.Name}:{et.Name}",
                context = ctxType.FullName,
                assembly = ctxType.Assembly.GetName().Name,
                entity = et.Name,
                clrType = et.ClrType.FullName,
                schema = et.GetSchema() ?? et.GetViewSchema(),
                table = et.GetTableName(),
                view = et.GetViewName(),
                key = pk?.Properties.Select(p => p.Name).ToArray(),
                owned = et.IsOwned(),
                ownedBy = ownership?.PrincipalEntityType.Name,
                properties = et.GetProperties().Select(p => new
                {
                    name = p.Name,
                    clrType = p.ClrType.Name,
                    column = p.GetColumnName(),
                    nullable = p.IsNullable,
                    shadow = p.IsShadowProperty()
                }).ToArray(),
                foreignKeys = fks.Where(f => !f.IsOwnership).Select(f => new
                {
                    to = f.PrincipalEntityType.Name,
                    properties = f.Properties.Select(p => p.Name).ToArray(),
                    required = f.IsRequired,
                    onDelete = f.DeleteBehavior.ToString()
                }).ToArray(),
                navigations = et.GetNavigations().Select(n => new
                {
                    name = n.Name,
                    target = n.TargetEntityType.Name,
                    collection = n.IsCollection
                }).ToArray()
            };
            facts.Add(fact);

            // 4. Deterministic classification. Each rule says why; ambiguous ones are flagged, not guessed.
            var keyProps = pk?.Properties.Select(p => p.Name).ToHashSet() ?? [];
            var fkProps = fks.SelectMany(f => f.Properties.Select(p => p.Name)).ToHashSet();
            string kind; string reason; bool ambiguous = false;

            if (et.IsOwned())
            { kind = "value-object-candidate"; reason = $"owned by {ownership?.PrincipalEntityType.ClrType.Name}: stored in its owner's row, no identity of its own"; }
            else if (pk is null)
            { kind = "read-model"; reason = "keyless: query/view shape, nothing tracked over time"; }
            else if (et.HasSharedClrType)
            { kind = "association"; reason = "shared-type entity (EF-generated join)"; }
            else if (keyProps.Count > 0 && keyProps.IsSubsetOf(fkProps))
            { kind = "association-or-child"; reason = "every key column is also a foreign key: identity borrowed from parents"; ambiguous = true; }
            else if (keyProps.Count > 1)
            { kind = "entity-candidate"; reason = $"composite key ({string.Join(", ", keyProps)}): natural key, check it is real identity"; ambiguous = true; }
            else
            { kind = "entity-candidate"; reason = $"own table {fact.schema}.{fact.table} with key {string.Join(", ", keyProps)}"; }

            candidates.Add(new { id = fact.id, entity = et.ClrType.Name, context = ctxType.Name, kind, reason, ambiguous });
            kindCounts[kind] = kindCounts.GetValueOrDefault(kind) + 1;
            if (ambiguous) ambiguousCount++;
        }
    }
    catch (Exception e)
    {
        errors.Add(new { context = ctxType.FullName, error = (e.InnerException ?? e).Message });
    }
}

void Write(string path, IEnumerable<object> rows) =>
    File.WriteAllLines(path, rows.Select(r => JsonSerializer.Serialize(r, json)));

Write(Path.Combine(factsDir, "persisted-types.jsonl"), facts);
Write(Path.Combine(factsDir, "extract-errors.jsonl"), errors);
Write(Path.Combine(derivedDir, "entity-candidates.jsonl"), candidates);

Console.WriteLine($"contexts: {contextTypes.Count}  persisted types: {facts.Count}  errors: {errors.Count}");
foreach (var (kind, n) in kindCounts) Console.WriteLine($"  {kind,-24} {n}");
Console.WriteLine($"  flagged ambiguous        {ambiguousCount}");
foreach (var e in errors) Console.WriteLine($"  ERROR {JsonSerializer.Serialize(e)}");
