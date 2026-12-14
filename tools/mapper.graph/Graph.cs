using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.FindSymbols;
using Microsoft.CodeAnalysis.MSBuild;

static class Graph
{
    static readonly HashSet<string> MapVerbs = ["MapGet", "MapPost", "MapPut", "MapPatch", "MapDelete"];
    // Methods that register a scheduled job with a name and a delegate. Repo-specific: chosen in recon (d009).
    static readonly HashSet<string> JobRegistrars = ["AddSweeper"];
    static string? InvokedName(InvocationExpressionSyntax inv) => inv.Expression switch
    {
        MemberAccessExpressionSyntax ma => ma.Name.Identifier.Text,
        IdentifierNameSyntax id => id.Identifier.Text,
        GenericNameSyntax g => g.Identifier.Text,
        _ => null
    };
    // A CLI entry: `if (args is ["verb", ...])`, also when guarded with && (e.g. `if (args is ["x", ..] && ...)`)
    static string[]? CliNames(IfStatementSyntax ifs)
    {
        var pat = ifs.Condition.DescendantNodesAndSelf(n => n is BinaryExpressionSyntax { RawKind: (int)SyntaxKind.LogicalAndExpression } || n is ParenthesizedExpressionSyntax || n == ifs.Condition)
            .OfType<IsPatternExpressionSyntax>()
            .FirstOrDefault(ip => ip.Expression is IdentifierNameSyntax { Identifier.Text: "args" } && ip.Pattern is ListPatternSyntax);
        if (pat?.Pattern is not ListPatternSyntax list) return null;
        var names = list.Patterns.FirstOrDefault()?.DescendantNodesAndSelf().OfType<LiteralExpressionSyntax>().Select(l => l.Token.ValueText).ToArray();
        return names is { Length: > 0 } ? names : null;
    }
    // Nodes that are their own entry: walked from the entry, not from the code around them.
    static bool IsEntryNode(SyntaxNode n) =>
        n is IfStatementSyntax ifs && CliNames(ifs) is not null
        || n is LambdaExpressionSyntax && n.Parent is ArgumentSyntax { Parent: ArgumentListSyntax { Parent: InvocationExpressionSyntax inv } }
           && InvokedName(inv) is { } nm && (MapVerbs.Contains(nm) || JobRegistrars.Contains(nm));

    static readonly HashSet<string> DiVerbs = ["AddScoped", "AddSingleton", "AddTransient", "AddHostedService", "TryAddScoped", "TryAddSingleton", "TryAddTransient", "AddHttpClient", "AddDbContext", "AddDbContextFactory"];

    public static async Task Run(string root, string entryProject)
    {
        using var ws = MSBuildWorkspace.Create();
        await ws.OpenProjectAsync(entryProject);
        var solution = ws.CurrentSolution;

        var comps = new Dictionary<SyntaxTree, Compilation>();
        var firstParty = new HashSet<string>();
        foreach (var p in solution.Projects)
            if (await p.GetCompilationAsync() is { } c) { firstParty.Add(c.AssemblyName!); foreach (var t in c.SyntaxTrees) comps[t] = c; }
        var models = new Dictionary<SyntaxTree, SemanticModel>();
        SemanticModel Model(SyntaxTree t) => models.TryGetValue(t, out var m) ? m : models[t] = comps[t].GetSemanticModel(t);
        string Rel(SyntaxTree t) => Path.GetRelativePath(root, t.FilePath).Replace('\\', '/');
        bool InSrc(SyntaxTree t) { var r = Rel(t); return r.StartsWith("src/") && !r.Contains("/obj/") && !r.Contains("/Migrations/"); }
        bool Ours(ISymbol s) => s.ContainingAssembly is { } a && firstParty.Contains(a.Name)
                                && s.OriginalDefinition.DeclaringSyntaxReferences.Any(r => comps.ContainsKey(r.SyntaxTree) && InSrc(r.SyntaxTree));
        static (string module, string layer) Place(string rel)
        {
            var p = rel.Split('/');
            var module = p.Length > 1 ? p[1] : "?";
            var layer = module == "Host" ? "Host" : p.Length > 3 ? p[2] : "ModuleRoot";   // the first folder under the project, whatever it is called; a file directly in the project folder has none
            return (module, layer);
        }
        static string Id(ISymbol s) => s is INamedTypeSymbol ? "type:" + (s.OriginalDefinition.GetDocumentationCommentId() ?? s.ToDisplayString())
                                     : "mem:" + (s.OriginalDefinition.GetDocumentationCommentId() ?? s.ToDisplayString());

        var elements = new Dictionary<string, Dictionary<string, object?>>();
        var relations = new HashSet<(string src, string dst, string type, string? sub)>();
        void El(string id, string level, string? parent, string name, Dictionary<string, object?>? extra = null)
        {
            if (elements.ContainsKey(id)) return;
            var e = new Dictionary<string, object?> { ["id"] = id, ["level"] = level, ["parent"] = parent, ["name"] = name };
            if (extra != null) foreach (var kv in extra) e[kv.Key] = kv.Value;
            elements[id] = e;
            if (parent != null) relations.Add((parent, id, "contains", null));
        }
        void Rel_(string src, string dst, string type, string? sub = null) { if (src != dst) relations.Add((src, dst, type, sub)); }
        // every call a member makes, in the order it is written, with the condition it sits under (S3 mechanism facts)
        var callSites = new List<Dictionary<string, object?>>();
        // every HTTP verb a member uses: from HttpClient method names and HttpMethod.X literals
        var httpVerbs = new List<Dictionary<string, object?>>();
        // every DI registration with where it sits: its file and line, and the nearest if/else it is under (the guard)
        var diBindings = new List<Dictionary<string, object?>>();

        El("sys", "system", null, "system");

        // ---------------- types and members ----------------
        var typeSymbols = new List<INamedTypeSymbol>();
        foreach (var (tree, _) in comps.Where(kv => InSrc(kv.Key)))
        {
            var model = Model(tree);
            foreach (var decl in (await tree.GetRootAsync()).DescendantNodes().OfType<BaseTypeDeclarationSyntax>())
            {
                if (model.GetDeclaredSymbol(decl) is not INamedTypeSymbol t) continue;
                var rel = Rel(tree); var (module, layer) = Place(rel);
                El($"mod:{module}", "module", "sys", module);
                El($"lay:{module}/{layer}", "layer", $"mod:{module}", layer, new() { ["module"] = module });
                var span = decl.GetLocation().GetLineSpan();
                var parent = t.ContainingType is { } outer ? Id(outer) : $"lay:{module}/{layer}";
                El(Id(t), "type", parent, t.Name, new()
                {
                    ["fullName"] = t.ToDisplayString(), ["module"] = module, ["layer"] = layer, ["file"] = rel,
                    ["start"] = span.StartLinePosition.Line + 1, ["end"] = span.EndLinePosition.Line + 1,
                    ["typeKind"] = t.IsRecord ? "record" : t.TypeKind.ToString().ToLowerInvariant(),
                    ["isAbstract"] = t.IsAbstract, ["isStatic"] = t.IsStatic, ["accessibility"] = t.DeclaredAccessibility.ToString().ToLowerInvariant(),
                    ["namespace"] = t.ContainingNamespace?.ToDisplayString(),
                    ["baseType"] = t.BaseType is { SpecialType: SpecialType.None } b && b.Name != "Object" ? b.ToDisplayString() : null,
                    ["interfaces"] = t.Interfaces.Select(i => i.OriginalDefinition.ToDisplayString()).ToArray(),
                    ["attributes"] = t.GetAttributes().Select(a => a.AttributeClass?.Name).Where(n => n != null).ToArray(),
                    ["lines"] = span.EndLinePosition.Line - span.StartLinePosition.Line + 1
                });
                typeSymbols.Add(t);
            }
        }

        foreach (var t in typeSymbols)
        {
            var tid = Id(t); var tEl = elements[tid];
            foreach (var m in t.GetMembers())
            {
                if (m.IsImplicitlyDeclared || m is INamedTypeSymbol) continue;
                if (m is IMethodSymbol { MethodKind: MethodKind.PropertyGet or MethodKind.PropertySet or MethodKind.EventAdd or MethodKind.EventRemove }) continue;
                var decl = m.DeclaringSyntaxReferences.FirstOrDefault(r => comps.ContainsKey(r.SyntaxTree) && InSrc(r.SyntaxTree))?.GetSyntax();
                if (decl is null) continue;
                if (decl is TypeDeclarationSyntax primary) { if (primary.ParameterList is null) continue; decl = primary.ParameterList; }  // primary constructor
                var span = decl.GetLocation().GetLineSpan();
                El(Id(m), "member", tid, m.Name, new()
                {
                    ["memberKind"] = m switch { IMethodSymbol ms => ms.MethodKind == MethodKind.Constructor ? "constructor" : "method", IPropertySymbol => "property", IFieldSymbol => "field", IEventSymbol => "event", _ => m.Kind.ToString().ToLowerInvariant() },
                    ["module"] = tEl["module"], ["layer"] = tEl["layer"], ["file"] = Rel(decl.SyntaxTree),
                    ["start"] = span.StartLinePosition.Line + 1, ["end"] = span.EndLinePosition.Line + 1,
                    ["accessibility"] = m.DeclaredAccessibility.ToString().ToLowerInvariant(), ["isStatic"] = m.IsStatic,
                    ["signature"] = m.ToDisplayString(SymbolDisplayFormat.MinimallyQualifiedFormat),
                    ["valueType"] = m switch { IPropertySymbol p => p.Type.ToDisplayString(), IFieldSymbol f => f.Type.ToDisplayString(), IMethodSymbol ms => ms.ReturnType.ToDisplayString(), _ => null },
                    ["setter"] = m is IPropertySymbol ps ? (ps.SetMethod is null ? "none" : ps.SetMethod.IsInitOnly ? "init" : ps.SetMethod.DeclaredAccessibility.ToString().ToLowerInvariant()) : null
                });
            }
        }

        // ---------------- type references (non-call dependencies) ----------------
        IEnumerable<INamedTypeSymbol> Inner(ITypeSymbol? t, int d = 0)
        {
            if (t is null || d > 4) yield break;
            if (t is IArrayTypeSymbol a) { foreach (var x in Inner(a.ElementType, d + 1)) yield return x; yield break; }
            if (t is INamedTypeSymbol n) { yield return n; foreach (var g in n.TypeArguments) foreach (var x in Inner(g, d + 1)) yield return x; }
        }
        foreach (var t in typeSymbols)
        {
            var tid = Id(t);
            if (t.BaseType is { } bt && Ours(bt)) Rel_(tid, Id(bt.OriginalDefinition), "inherits");
            foreach (var i in t.Interfaces) if (Ours(i)) Rel_(tid, Id(i.OriginalDefinition), "implements");
            foreach (var m in t.GetMembers())
            {
                IEnumerable<(ITypeSymbol, string)> refs = m switch
                {
                    IFieldSymbol f => [(f.Type, "field")],
                    IPropertySymbol p => [(p.Type, "property")],
                    IMethodSymbol { MethodKind: MethodKind.Constructor } c => c.Parameters.Select(p => (p.Type, "injected")),
                    IMethodSymbol ms => ms.Parameters.Select(p => (p.Type, "parameter")).Append((ms.ReturnType, "returns")),
                    _ => []
                };
                foreach (var (rt, sub) in refs) foreach (var n in Inner(rt)) if (Ours(n)) Rel_(tid, Id(n.OriginalDefinition), "references", sub);
            }
        }

        // ---------------- bodies: calls, property reads/writes, DI, external, entries ----------------
        var implCache = new Dictionary<string, List<IMethodSymbol>>();
        async Task<List<IMethodSymbol>> Impls(IMethodSymbol m)
        {
            var k = Id(m); if (implCache.TryGetValue(k, out var v)) return v;
            var list = new List<IMethodSymbol>();
            if (m.ContainingType.TypeKind == TypeKind.Interface) list.AddRange((await SymbolFinder.FindImplementationsAsync(m.OriginalDefinition, solution)).OfType<IMethodSymbol>());
            else if (m.IsAbstract || m.IsVirtual) list.AddRange((await SymbolFinder.FindOverridesAsync(m.OriginalDefinition, solution)).OfType<IMethodSymbol>());
            return implCache[k] = list.Where(Ours).ToList();
        }

        async Task Body(string from, SyntaxNode body, SemanticModel model)
        {
            foreach (var n in body.DescendantNodes(c => c == body || !IsEntryNode(c)))
            {
                if (n is MemberAccessExpressionSyntax hv && hv.Name.Identifier.Text is "Get" or "Post" or "Put" or "Patch" or "Delete"
                    && model.GetTypeInfo(hv).Type?.ToDisplayString() == "System.Net.Http.HttpMethod")
                    httpVerbs.Add(new() { ["member"] = from, ["verb"] = hv.Name.Identifier.Text.ToUpperInvariant(), ["how"] = "HttpMethod." + hv.Name.Identifier.Text });
                switch (n)
                {
                    case InvocationExpressionSyntax or BaseObjectCreationExpressionSyntax when model.GetSymbolInfo(n).Symbol is IMethodSymbol target:
                    {
                        var t = target.ReducedFrom ?? target;
                        if (t.ContainingType?.Name is "HttpClient" or "HttpClientJsonExtensions")
                        {
                            var vn = t.Name.StartsWith("Get") ? "GET" : t.Name.StartsWith("Post") ? "POST" : t.Name.StartsWith("Put") ? "PUT" : t.Name.StartsWith("Patch") ? "PATCH" : t.Name.StartsWith("Delete") ? "DELETE" : t.Name.StartsWith("Send") ? "SEND" : null;
                            if (vn != null) httpVerbs.Add(new() { ["member"] = from, ["verb"] = vn, ["how"] = "HttpClient." + t.Name });
                            var host = n.Ancestors().OfType<BaseTypeDeclarationSyntax>().FirstOrDefault()?.Identifier.Text ?? "?";
                            El($"ext:{host}", "external", "sys", host, new() { ["via"] = "http" });
                            Rel_(from, $"ext:{host}", "calls-external", "http");
                        }
                        if (Ours(t)) Rel_(from, Id(t), "calls", n is InvocationExpressionSyntax ? "direct" : "construct");
                        if (Ours(t) && n is InvocationExpressionSyntax)
                        {
                            // the nearest branch or loop this call sits inside, within this body
                            string? under = null, cond = null;
                            foreach (var a in n.Ancestors())
                            {
                                if (a == body) break;
                                if (a is IfStatementSyntax ifs2)
                                {
                                    if (ifs2.Condition.Span.Contains(n.Span)) continue;
                                    under = ifs2.Else != null && ifs2.Else.Span.Contains(n.Span) ? "else" : "if"; cond = ifs2.Condition.ToString(); break;
                                }
                                if (a is ForEachStatementSyntax fe) { under = "each"; cond = fe.Expression.ToString(); break; }
                                if (a is WhileStatementSyntax wh) { under = "while"; cond = wh.Condition.ToString(); break; }
                                if (a is SwitchSectionSyntax ss) { under = "case"; cond = string.Join(" ", ss.Labels.Select(l => l.ToString())); break; }
                                if (a is CatchClauseSyntax) { under = "catch"; break; }
                                if (a is ConditionalExpressionSyntax ce && !ce.Condition.Span.Contains(n.Span)) { under = ce.WhenFalse.Span.Contains(n.Span) ? "else" : "if"; cond = ce.Condition.ToString(); break; }
                            }
                            if (cond != null) { cond = System.Text.RegularExpressions.Regex.Replace(cond, @"\s+", " "); if (cond.Length > 90) cond = cond[..87] + "..."; }
                            callSites.Add(new() { ["from"] = from, ["to"] = Id(t), ["line"] = n.GetLocation().GetLineSpan().StartLinePosition.Line + 1, ["pos"] = n.SpanStart, ["under"] = under, ["cond"] = cond });
                        }
                        if (Ours(t)) foreach (var impl in await Impls(t)) Rel_(from, Id(impl), "calls", t.ContainingType!.TypeKind == TypeKind.Interface ? "via-interface" : "via-override");
                        if (DiVerbs.Contains(t.Name) && target.TypeArguments.Length > 0)
                        {
                            var args = target.TypeArguments.OfType<INamedTypeSymbol>().ToArray();
                            if (args.Length == 0) break;
                            var service = args[0]; var impl = args.Length > 1 ? args[1] : args[0];
                            if (Ours(service) && Ours(impl))
                            {
                                Rel_(Id(service.OriginalDefinition), Id(impl.OriginalDefinition), "di-binds", t.Name);
                                var line = n.GetLocation().GetLineSpan();
                                var guard = n.Ancestors().OfType<IfStatementSyntax>().FirstOrDefault();
                                string? branch = null;
                                if (guard != null) branch = guard.Statement.Span.Contains(n.Span) ? "then" : guard.Else != null && guard.Else.Span.Contains(n.Span) ? "else" : "condition";
                                diBindings.Add(new() {
                                    ["service"] = Id(service.OriginalDefinition), ["impl"] = Id(impl.OriginalDefinition), ["verb"] = t.Name,
                                    ["file"] = Path.GetRelativePath(root, line.Path).Replace('\\', '/'), ["line"] = line.StartLinePosition.Line + 1, ["in"] = from,
                                    ["guard"] = guard == null ? null : $"{Path.GetRelativePath(root, guard.GetLocation().GetLineSpan().Path).Replace('\\', '/')}:{guard.GetLocation().GetLineSpan().StartLinePosition.Line + 1}",
                                    ["condition"] = guard?.Condition.ToString(), ["branch"] = branch });
                            }
                        }
                        break;
                    }
                    case IdentifierNameSyntax id when model.GetSymbolInfo(id).Symbol is IPropertySymbol or IFieldSymbol && model.GetSymbolInfo(id).Symbol is { } ps && Ours(ps):
                    {
                        var parent = id.Parent is MemberAccessExpressionSyntax ma && ma.Name == id ? (SyntaxNode)ma : id;
                        var isWrite = parent.Parent is AssignmentExpressionSyntax asg && asg.Left == parent
                                   || parent.Parent is PrefixUnaryExpressionSyntax or PostfixUnaryExpressionSyntax && parent.Parent.Kind() is SyntaxKind.PreIncrementExpression or SyntaxKind.PostIncrementExpression or SyntaxKind.PreDecrementExpression or SyntaxKind.PostDecrementExpression;
                        var inInit = parent.Parent is AssignmentExpressionSyntax { Parent: InitializerExpressionSyntax };
                        Rel_(from, Id(ps), isWrite ? "writes" : "reads", inInit ? "initializer" : null);
                        break;
                    }
                }
            }
        }

        foreach (var t in typeSymbols)
            foreach (var m in t.GetMembers())
            {
                var decl = m.DeclaringSyntaxReferences.FirstOrDefault(r => comps.ContainsKey(r.SyntaxTree) && InSrc(r.SyntaxTree))?.GetSyntax();
                if (decl is null || !elements.ContainsKey(Id(m))) continue;
                if (decl is TypeDeclarationSyntax primary) { if (primary.ParameterList is null) continue; decl = primary.ParameterList; }
                await Body(Id(m), decl, Model(decl.SyntaxTree));
            }

        // top-level statements (Program.cs): a synthetic member so DI wiring and startup calls are seen
        foreach (var (tree, _) in comps.Where(kv => InSrc(kv.Key)))
        {
            var cu = (CompilationUnitSyntax)await tree.GetRootAsync();
            var globals = cu.Members.OfType<GlobalStatementSyntax>().ToList();
            if (globals.Count == 0) continue;
            var rel = Rel(tree); var (module, layer) = Place(rel);
            El($"mod:{module}", "module", "sys", module);
            El($"lay:{module}/{layer}", "layer", $"mod:{module}", layer, new() { ["module"] = module });
            El("type:T:Program", "type", $"lay:{module}/{layer}", "Program", new() { ["fullName"] = "Program", ["module"] = module, ["layer"] = layer, ["file"] = rel, ["typeKind"] = "class" });
            var first = globals.First().GetLocation().GetLineSpan(); var last = globals.Last().GetLocation().GetLineSpan();
            var mid = "mem:M:Program.<top-level>";
            El(mid, "member", "type:T:Program", "<top-level>", new() { ["memberKind"] = "top-level", ["module"] = module, ["layer"] = layer, ["file"] = rel,
                ["start"] = first.StartLinePosition.Line + 1, ["end"] = last.EndLinePosition.Line + 1 });
            foreach (var g in globals) await Body(mid, g, Model(tree));
        }

        // entries
        var groupPrefix = new Func<ExpressionSyntax?, SemanticModel, int, string>((_, _, _) => "");
        groupPrefix = (recv, model, depth) =>
        {
            if (recv is null || depth > 6) return "";
            return recv switch
            {
                InvocationExpressionSyntax inv when model.GetSymbolInfo(inv).Symbol is IMethodSymbol m =>
                    groupPrefix((inv.Expression as MemberAccessExpressionSyntax)?.Expression, model, depth + 1)
                    + (m.Name == "MapGroup" && inv.ArgumentList.Arguments.FirstOrDefault() is { } a && model.GetConstantValue(a.Expression).Value is string g ? g : ""),
                IdentifierNameSyntax id when model.GetSymbolInfo(id).Symbol is ILocalSymbol l
                    && l.DeclaringSyntaxReferences.FirstOrDefault()?.GetSyntax() is VariableDeclaratorSyntax { Initializer.Value: var init } => groupPrefix(init, Model(init.SyntaxTree), depth + 1),
                IdentifierNameSyntax id when model.GetSymbolInfo(id).Symbol is IParameterSymbol => "{group}",
                _ => ""
            };
        };
        string? Owner(SyntaxNode n, SemanticModel model) =>
            n.Ancestors().FirstOrDefault(a => a is BaseMethodDeclarationSyntax or PropertyDeclarationSyntax or AccessorDeclarationSyntax) is { } o
            && model.GetDeclaredSymbol(o is AccessorDeclarationSyntax ? o.Parent!.Parent! : o) is { } s && elements.ContainsKey(Id(s)) ? Id(s) : null;

        foreach (var (tree, _) in comps.Where(kv => InSrc(kv.Key)))
        {
            var model = Model(tree); var rel = Rel(tree); var (module, layer) = Place(rel);
            var rootNode = await tree.GetRootAsync();
            foreach (var inv in rootNode.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                if (model.GetSymbolInfo(inv).Symbol is not IMethodSymbol m || !MapVerbs.Contains(m.Name)) continue;
                var a = inv.ArgumentList.Arguments;
                if (a.Count < 2 || model.GetConstantValue(a[0].Expression).Value is not string pattern) continue;
                var verb = m.Name[3..].ToUpperInvariant();
                var route = groupPrefix((inv.Expression as MemberAccessExpressionSyntax)?.Expression, model, 0) + pattern;
                var id = $"ent:http:{verb} {route}";
                var line = inv.GetLocation().GetLineSpan().StartLinePosition.Line + 1;
                El(id, "entry", "sys", $"{verb} {route}", new() { ["entryKind"] = "http", ["module"] = module, ["layer"] = layer, ["file"] = rel, ["start"] = line, ["end"] = inv.GetLocation().GetLineSpan().EndLinePosition.Line + 1, ["declaredIn"] = Owner(inv, model) });
                var h = a[1].Expression;
                if (h is LambdaExpressionSyntax lam) await Body(id, lam, model);
                else if ((model.GetSymbolInfo(h).Symbol ?? model.GetSymbolInfo(h).CandidateSymbols.FirstOrDefault()) is IMethodSymbol hm && Ours(hm)) Rel_(id, Id(hm), "calls", "handler");
            }
            foreach (var inv in rootNode.DescendantNodes().OfType<InvocationExpressionSyntax>())
            {
                if (InvokedName(inv) is not { } nm || !JobRegistrars.Contains(nm)) continue;
                var a = inv.ArgumentList.Arguments;
                if (a.Count < 2 || model.GetConstantValue(a[0].Expression).Value is not string jobName) continue;
                var id = $"ent:background:{jobName}";
                var sp = inv.GetLocation().GetLineSpan();
                El(id, "entry", "sys", jobName, new() { ["entryKind"] = "background", ["module"] = module, ["layer"] = layer, ["file"] = rel,
                    ["start"] = sp.StartLinePosition.Line + 1, ["end"] = sp.EndLinePosition.Line + 1, ["schedule"] = a[1].Expression.ToString(), ["declaredIn"] = Owner(inv, model) });
                foreach (var lam in a.Select(x => x.Expression).OfType<LambdaExpressionSyntax>()) await Body(id, lam, model);
            }
            foreach (var ifs in rootNode.DescendantNodes().OfType<IfStatementSyntax>())
            {
                if (CliNames(ifs) is not { } names) continue;
                var id = $"ent:cli:{string.Join('|', names)}";
                var sp = ifs.GetLocation().GetLineSpan();
                El(id, "entry", "sys", string.Join('|', names), new() { ["entryKind"] = "cli", ["module"] = module, ["layer"] = layer, ["file"] = rel, ["start"] = sp.StartLinePosition.Line + 1, ["end"] = sp.EndLinePosition.Line + 1 });
                await Body(id, ifs.Statement, model);
            }
        }
        foreach (var t in typeSymbols)
        {
            var isBg = false; for (var b = t.BaseType; b is not null; b = b.BaseType) if (b.Name == "BackgroundService") isBg = true;
            var start = isBg ? t.GetMembers("ExecuteAsync").OfType<IMethodSymbol>().FirstOrDefault()
                      : t.AllInterfaces.Any(i => i.Name == "IHostedService") ? t.GetMembers("StartAsync").OfType<IMethodSymbol>().FirstOrDefault() : null;
            if (start is null || !elements.ContainsKey(Id(start))) continue;
            var te = elements[Id(t)];
            var id = $"ent:background:{t.Name}";
            El(id, "entry", "sys", t.Name, new() { ["entryKind"] = "background", ["module"] = te["module"], ["layer"] = te["layer"], ["file"] = te["file"], ["start"] = te["start"], ["end"] = te["end"] });
            Rel_(id, Id(start), "calls", "handler");
        }

        var jo = new JsonSerializerOptions { WriteIndented = false };
        Directory.CreateDirectory(Path.Combine(root, "map/facts"));
        File.WriteAllLines(Path.Combine(root, "map/facts/call-sites.jsonl"),
            callSites.Select(b => System.Text.Json.JsonSerializer.Serialize(b)).Distinct());
        File.WriteAllLines(Path.Combine(root, "map/facts/http-verbs.jsonl"),
            httpVerbs.Select(b => System.Text.Json.JsonSerializer.Serialize(b)).Distinct().OrderBy(x => x));
        File.WriteAllLines(Path.Combine(root, "map/facts/di-bindings.jsonl"),
            diBindings.Select(b => System.Text.Json.JsonSerializer.Serialize(b)).Distinct().OrderBy(x => x));
        File.WriteAllLines(Path.Combine(root, "map/facts/graph-elements.jsonl"),
            elements.Values.OrderBy(e => (string)e["id"]!, StringComparer.Ordinal).Select(e => JsonSerializer.Serialize(e, jo)));
        File.WriteAllLines(Path.Combine(root, "map/facts/graph-relations.jsonl"),
            relations.OrderBy(r => r.src, StringComparer.Ordinal).ThenBy(r => r.dst, StringComparer.Ordinal).ThenBy(r => r.type).ThenBy(r => r.sub)
                .Select(r => JsonSerializer.Serialize(new { src = r.src, dst = r.dst, type = r.type, sub = r.sub }, jo)));
        Console.WriteLine($"elements: {elements.Count}  " + string.Join(", ", elements.Values.GroupBy(e => e["level"]).Select(g => $"{g.Key} {g.Count()}")));
        Console.WriteLine($"relations: {relations.Count}  " + string.Join(", ", relations.GroupBy(r => r.type).OrderByDescending(g => g.Count()).Select(g => $"{g.Key} {g.Count()}")));
    }
}
