using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.MSBuild;

static class Extractor
{
    record Link(string id, string member, string file, int line, string direction, string row, string rowFact, string domain, string via);

    public static async Task Run(string root, string entry)
    {
        // Row types come from extractor #1's facts, keyed by full CLR name.
        var rows = File.ReadLines(Path.Combine(root, "map/facts/persisted-types.jsonl"))
            .Select(l => JsonDocument.Parse(l).RootElement)
            .GroupBy(e => e.GetProperty("clrType").GetString()!.Replace('+', '.'))
            .ToDictionary(g => g.Key, g => g.First().GetProperty("id").GetString()!);

        using var ws = MSBuildWorkspace.Create();
        await ws.OpenProjectAsync(entry);
        var load = ws.Diagnostics.Where(d => d.Kind == WorkspaceDiagnosticKind.Failure).Select(d => d.Message).ToList();

        var domainCache = new Dictionary<ISymbol, bool>(SymbolEqualityComparer.Default);
        bool IsDomain(INamedTypeSymbol t)
        {
            if (domainCache.TryGetValue(t, out var v)) return v;
            v = t.DeclaringSyntaxReferences.Any(r => r.SyntaxTree.FilePath.Replace('\\', '/').Contains("/Domain/"));
            return domainCache[t] = v;
        }
        static string Name(ITypeSymbol t) => t.OriginalDefinition.ToDisplayString();

        // Unwrap List<Row>, Row[], Task<Row?> ... to the types inside.
        static IEnumerable<INamedTypeSymbol> Flatten(ITypeSymbol? t, int depth = 0)
        {
            if (t is null || depth > 4) yield break;
            if (t is IArrayTypeSymbol a) { foreach (var x in Flatten(a.ElementType, depth + 1)) yield return x; yield break; }
            if (t is INamedTypeSymbol n)
            {
                yield return n;
                foreach (var arg in n.TypeArguments) foreach (var x in Flatten(arg, depth + 1)) yield return x;
            }
        }

        var links = new List<Link>();
        var seen = new HashSet<string>();
        var compileErrors = 0;

        foreach (var project in ws.CurrentSolution.Projects.OrderBy(p => p.Name))
        {
            var comp = await project.GetCompilationAsync();
            if (comp is null) continue;
            compileErrors += comp.GetDiagnostics().Count(d => d.Severity == DiagnosticSeverity.Error);

            foreach (var tree in comp.SyntaxTrees)
            {
                var path = tree.FilePath.Replace('\\', '/');
                if (path.Contains("/obj/") || path.Contains("/Migrations/")) continue;
                var model = comp.GetSemanticModel(tree);
                var rel = Path.GetRelativePath(root, tree.FilePath).Replace('\\', '/');

                // A "member" is any method-like body: method, ctor, property, local function.
                var members = (await tree.GetRootAsync()).DescendantNodes()
                    .Where(n => n is BaseMethodDeclarationSyntax or PropertyDeclarationSyntax or LocalFunctionStatementSyntax)
                    .Where(n => !n.Ancestors().Any(a => a is BaseMethodDeclarationSyntax or LocalFunctionStatementSyntax)); // outermost only

                foreach (var member in members)
                {
                    var created = new List<(INamedTypeSymbol type, string via)>();
                    var handled = new HashSet<INamedTypeSymbol>(SymbolEqualityComparer.Default);

                    foreach (var node in member.DescendantNodesAndSelf())
                    {
                        switch (node)
                        {
                            case BaseObjectCreationExpressionSyntax oc when model.GetTypeInfo(oc).Type is INamedTypeSymbol ct:
                                created.Add((ct, "new")); break;
                            case InvocationExpressionSyntax inv when model.GetSymbolInfo(inv).Symbol is IMethodSymbol m:
                                foreach (var t in Flatten(m.ReturnType)) created.Add((t, "call:" + m.Name)); break;
                            case ParameterSyntax p when model.GetDeclaredSymbol(p) is IParameterSymbol ps:
                                foreach (var t in Flatten(ps.Type)) handled.Add(t); break;
                            case ExpressionSyntax e when e is IdentifierNameSyntax or MemberAccessExpressionSyntax:
                                foreach (var t in Flatten(model.GetTypeInfo(e).Type)) handled.Add(t); break;
                        }
                    }

                    var memberSym = model.GetDeclaredSymbol(member);
                    var memberName = memberSym is null ? "?" : $"{memberSym.ContainingType?.Name}.{memberSym.Name}";
                    var line = member.GetLocation().GetLineSpan().StartLinePosition.Line + 1;

                    var handledRows = handled.Where(t => rows.ContainsKey(Name(t))).ToList();
                    var handledDomain = handled.Where(IsDomain).ToList();

                    foreach (var (type, via) in created)
                    {
                        if (IsDomain(type))
                            foreach (var r in handledRows) Add("load", r, type, via);
                        else if (rows.ContainsKey(Name(type)))
                            foreach (var d in handledDomain) Add("save", type, d, via);
                    }

                    void Add(string dir, INamedTypeSymbol row, INamedTypeSymbol dom, string via)
                    {
                        var key = $"{dir}|{Name(row)}|{Name(dom)}|{rel}|{line}";
                        if (!seen.Add(key)) return;
                        links.Add(new Link($"tl:{links.Count + 1:D4}", memberName, rel, line, dir,
                            Name(row), rows[Name(row)], Name(dom), via));
                    }
                }
            }
        }

        // Derived: per Row, which Domain types it loads into / saves from, ranked by evidence.
        var rowMap = rows.Keys.OrderBy(k => k, StringComparer.Ordinal).Select(row =>
        {
            var mine = links.Where(l => l.row == row).ToList();
            var ranked = mine.GroupBy(l => l.domain)
                .Select(g => new { domain = g.Key, evidence = g.Count(), directions = g.Select(x => x.direction).Distinct().OrderBy(x => x).ToArray(), links = g.Select(x => x.id).ToArray() })
                .OrderByDescending(x => x.evidence).ThenBy(x => x.domain).ToList();
            var status = ranked.Count == 0 ? "unlinked"
                       : ranked.Count == 1 || ranked[0].evidence >= 2 * ranked[1].evidence ? "linked"
                       : "ambiguous";
            return new { row, fact = rows[row], status, primary = ranked.FirstOrDefault()?.domain, candidates = ranked };
        }).ToList();

        var jo = new JsonSerializerOptions { WriteIndented = false };
        File.WriteAllLines(Path.Combine(root, "map/facts/type-links.jsonl"), links.Select(l => JsonSerializer.Serialize(l, jo)));
        File.WriteAllLines(Path.Combine(root, "map/derived/row-domain-map.jsonl"), rowMap.Select(r => JsonSerializer.Serialize(r, jo)));

        Console.WriteLine($"projects: {ws.CurrentSolution.Projects.Count()}  load failures: {load.Count}  compile errors: {compileErrors}");
        Console.WriteLine($"links: {links.Count}  (load {links.Count(l => l.direction == "load")}, save {links.Count(l => l.direction == "save")})");
        foreach (var g in rowMap.GroupBy(r => r.status).OrderBy(g => g.Key)) Console.WriteLine($"  rows {g.Key,-10} {g.Count()}");
        foreach (var f in load.Take(5)) Console.WriteLine($"  LOAD FAILURE: {f}");
    }
}
