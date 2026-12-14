using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.MSBuild;

static class Census
{
    record Site(string id, string kind, string? subkind, string module, string layer, string file, int line,
                string member, string containingType, string[] reads, string? writes, string? target, string? sql, string text);
    static readonly HashSet<string> LinqPredicates = ["Where", "Any", "All", "First", "FirstOrDefault", "Single", "SingleOrDefault", "Last", "LastOrDefault", "Count", "LongCount", "TakeWhile", "SkipWhile"];
    static readonly HashSet<string> Aggregates = ["Sum", "Average", "Min", "Max", "MinBy", "MaxBy", "Round", "Ceiling", "Floor", "Abs", "Clamp"];
    static readonly HashSet<string> SqlCalls = ["FromSql", "FromSqlRaw", "FromSqlInterpolated", "SqlQuery", "SqlQueryRaw", "ExecuteSql", "ExecuteSqlRaw", "ExecuteSqlInterpolated", "ExecuteSqlAsync", "ExecuteSqlRawAsync", "ExecuteSqlInterpolatedAsync"];
    static readonly Regex SqlStart = new(@"^\s*(select|insert\s+into|update\s+[\w.""]+\s+(\w+\s+)?set|delete\s+from|with\s+(recursive\s+)?\w+\s+as|copy\s+[\w.""]+|merge\s+into)\b", RegexOptions.IgnoreCase | RegexOptions.Compiled);
    static readonly HashSet<string> BulkCalls = ["ExecuteUpdate", "ExecuteUpdateAsync", "ExecuteDelete", "ExecuteDeleteAsync"];

    public static async Task Run(string root, string entry)
    {
        var rows = File.ReadLines(Path.Combine(root, "map/facts/persisted-types.jsonl"))
            .Select(l => JsonDocument.Parse(l).RootElement.GetProperty("clrType").GetString()!.Replace('+', '.'))
            .ToHashSet();

        using var ws = MSBuildWorkspace.Create();
        await ws.OpenProjectAsync(entry);

        var domainCache = new Dictionary<ISymbol, bool>(SymbolEqualityComparer.Default);
        bool IsDomain(INamedTypeSymbol t) => domainCache.TryGetValue(t, out var v) ? v
            : domainCache[t] = t.DeclaringSyntaxReferences.Any(r => r.SyntaxTree.FilePath.Replace('\\', '/').Contains("/Domain/"));
        bool IsBusiness(INamedTypeSymbol? t) => t is not null && t.TypeKind != TypeKind.Enum
            && (rows.Contains(t.OriginalDefinition.ToDisplayString()) || IsDomain(t.OriginalDefinition));
        static string Short(ISymbol s) => $"{s.ContainingType?.Name}.{s.Name}";
        static string Full(ISymbol s) => $"{s.ContainingType?.OriginalDefinition.ToDisplayString()}.{s.Name}";
        var guard = new Regex(@"\bis\s+(not\s+)?null\b|\bis\s*(not\s*)?\{|[!=]=\s*null|\.HasValue\b|\bis\s+not\s*\{", RegexOptions.Compiled);
        var types = new Dictionary<string, object>();

        var sites = new List<Site>();

        foreach (var project in ws.CurrentSolution.Projects.OrderBy(p => p.Name))
        {
            var comp = await project.GetCompilationAsync();
            if (comp is null) continue;

            foreach (var t in comp.GetSymbolsWithName(_ => true, SymbolFilter.Type).OfType<INamedTypeSymbol>())
            {
                if (!IsBusiness(t) || t.DeclaringSyntaxReferences.Length == 0) continue;
                var full = t.OriginalDefinition.ToDisplayString();
                if (types.ContainsKey(full)) continue;
                types[full] = new
                {
                    type = full,
                    kind = t.IsRecord ? "record" : t.TypeKind.ToString().ToLowerInvariant(),
                    isRow = rows.Contains(full),
                    file = Path.GetRelativePath(root, t.DeclaringSyntaxReferences[0].SyntaxTree.FilePath).Replace('\\', '/'),
                    properties = t.GetMembers().OfType<IPropertySymbol>().Where(p => !p.IsImplicitlyDeclared).Select(p => new
                    {
                        name = p.Name, type = p.Type.ToDisplayString(),
                        setter = p.SetMethod is null ? "none" : p.SetMethod.IsInitOnly ? "init" : p.SetMethod.DeclaredAccessibility.ToString().ToLowerInvariant()
                    }).ToArray(),
                    methods = t.GetMembers().OfType<IMethodSymbol>()
                        .Where(m => m.MethodKind == MethodKind.Ordinary && !m.IsImplicitlyDeclared && m.DeclaredAccessibility is Accessibility.Public or Accessibility.Internal)
                        .Select(m => new { name = m.Name, isStatic = m.IsStatic, returns = m.ReturnType.ToDisplayString(), parameters = string.Join(", ", m.Parameters.Select(p => $"{p.Type.ToDisplayString()} {p.Name}")) })
                        .ToArray()
                };
            }

            foreach (var tree in comp.SyntaxTrees)
            {
                var path = tree.FilePath.Replace('\\', '/');
                if (path.Contains("/obj/") || path.Contains("/Migrations/") || !path.Contains("/src/")) continue;
                var rel = Path.GetRelativePath(root, tree.FilePath).Replace('\\', '/');
                var parts = rel.Split('/');                         // src/<Module>/<Layer>/...
                var module = parts.Length > 1 ? parts[1] : "?";
                var layer = module == "Host" ? "Host" : parts.Length > 3 ? parts[2] : "ModuleRoot";   // the first folder under the project, whatever it is called
                var model = comp.GetSemanticModel(tree);
                var rootNode = await tree.GetRootAsync();

                // Business fields read anywhere inside a node (own-property reads inside a domain class included).
                string[] Reads(SyntaxNode n) => n.DescendantNodesAndSelf().OfType<IdentifierNameSyntax>()
                    .Select(id => model.GetSymbolInfo(id).Symbol)
                    .Where(s => s is IPropertySymbol or IFieldSymbol { IsConst: false } && IsBusiness(s.ContainingType))
                    .Select(s => Full(s!)).Distinct().OrderBy(x => x).Take(12).ToArray();

                void Add(string kind, string? sub, SyntaxNode at, string[] reads, string? writes = null, string? target = null, string? sql = null)
                {
                    if (kind == "decision" && path.Contains("/Infrastructure/Persistence/") && guard.IsMatch(at.ToString())) kind = "mapping-guard";
                    var owner = at.Ancestors().FirstOrDefault(a => a is BaseMethodDeclarationSyntax or PropertyDeclarationSyntax or LocalFunctionStatementSyntax or AccessorDeclarationSyntax);
                    var sym = owner is null ? null : model.GetDeclaredSymbol(owner);
                    var typeDecl = at.Ancestors().OfType<BaseTypeDeclarationSyntax>().FirstOrDefault();
                    var text = Regex.Replace(at.ToString(), @"\s+", " ");
                    sites.Add(new Site($"ls:{sites.Count + 1:D5}", kind, sub, module, layer, rel,
                        at.GetLocation().GetLineSpan().StartLinePosition.Line + 1,
                        sym is null ? "?" : Short(sym), typeDecl?.Identifier.Text ?? "(top-level)",
                        reads, writes, target, sql, text.Length > 140 ? text[..140] + "…" : text));
                }

                foreach (var node in rootNode.DescendantNodes())
                {
                    switch (node)
                    {
                        // ---- decisions ----
                        case IfStatementSyntax s: Add("decision", "if", s.Condition, Reads(s.Condition)); break;
                        case SwitchStatementSyntax s: Add("decision", "switch", s.Expression, Reads(s.Expression)); break;
                        case SwitchExpressionSyntax s: Add("decision", "switch", s.GoverningExpression, Reads(s.GoverningExpression)); break;
                        case ConditionalExpressionSyntax s: Add("decision", "ternary", s.Condition, Reads(s.Condition)); break;
                        case InvocationExpressionSyntax inv when model.GetSymbolInfo(inv).Symbol is IMethodSymbol m:
                        {
                            var ns = m.ContainingNamespace?.ToDisplayString() ?? "";
                            var lambda = inv.ArgumentList.Arguments.Select(a => a.Expression).OfType<LambdaExpressionSyntax>().FirstOrDefault();
                            if (m.MethodKind == MethodKind.Ordinary && !rows.Contains(m.ContainingType.OriginalDefinition.ToDisplayString()) && IsBusiness(m.ContainingType))
                                Add("call", m.IsStatic ? "static" : "instance", inv, [], target: Full(m));
                            if (LinqPredicates.Contains(m.Name) && lambda is not null && Reads(lambda.Body) is { Length: > 0 } pr)
                                Add("decision", ns.StartsWith("Microsoft.EntityFrameworkCore") || m.ContainingType.Name == "Queryable" ? "query-filter" : "linq-filter", lambda.Body, pr);
                            else if (Aggregates.Contains(m.Name) && Reads(inv) is { Length: > 0 } ar)
                                Add("calculation", m.Name, inv, ar);
                            else if (BulkCalls.Contains(m.Name))
                                Add("bulk-update", m.Name, inv, Reads(inv));
                            else if (SqlCalls.Contains(m.Name) && inv.ArgumentList.Arguments.FirstOrDefault()?.Expression is { } sqlArg)
                                AddSql(m.Name, sqlArg);
                            else if (m.Name is "SetValue" or "GetValue" && m.ContainingType.Name is "PropertyInfo" or "FieldInfo"
                                  || m.Name == "CreateInstance" && m.ContainingType.Name == "Activator"
                                  || m.Name.StartsWith("Deserialize") && m.TypeArguments.Any(t => IsBusiness(t as INamedTypeSymbol)))
                                Add("blind-spot", m.Name, inv, Reads(inv));
                            break;
                        }
                        // ---- calculations (outermost arithmetic only, numeric only) ----
                        case BinaryExpressionSyntax b when b.Kind() is SyntaxKind.AddExpression or SyntaxKind.SubtractExpression or SyntaxKind.MultiplyExpression or SyntaxKind.DivideExpression or SyntaxKind.ModuloExpression
                                && b.Parent is not BinaryExpressionSyntax { RawKind: (int)SyntaxKind.AddExpression or (int)SyntaxKind.SubtractExpression or (int)SyntaxKind.MultiplyExpression or (int)SyntaxKind.DivideExpression or (int)SyntaxKind.ModuloExpression }
                                && b.Parent is not ParenthesizedExpressionSyntax { Parent: BinaryExpressionSyntax }
                                && model.GetTypeInfo(b).Type is { SpecialType: SpecialType.System_Decimal or SpecialType.System_Double or SpecialType.System_Single or SpecialType.System_Int32 or SpecialType.System_Int64 }
                                && Reads(b) is { Length: > 0 } cr:
                            Add("calculation", "arithmetic", b, cr); break;
                        // ---- state changes ----
                        case AssignmentExpressionSyntax a when model.GetSymbolInfo(a.Left).Symbol is IPropertySymbol or IFieldSymbol && model.GetSymbolInfo(a.Left).Symbol is { } target && IsBusiness(target.ContainingType):
                            Add(a.Parent is InitializerExpressionSyntax ? "init" : "write", a.Kind().ToString(), a, Reads(a.Right), Full(target)); break;
                        case PostfixUnaryExpressionSyntax or PrefixUnaryExpressionSyntax when node.Kind() is SyntaxKind.PostIncrementExpression or SyntaxKind.PostDecrementExpression or SyntaxKind.PreIncrementExpression or SyntaxKind.PreDecrementExpression:
                        {
                            var operand = node is PostfixUnaryExpressionSyntax po ? po.Operand : ((PrefixUnaryExpressionSyntax)node).Operand;
                            if (model.GetSymbolInfo(operand).Symbol is IPropertySymbol or IFieldSymbol && model.GetSymbolInfo(operand).Symbol is { } t && IsBusiness(t.ContainingType))
                                Add("write", "increment", node, [], Full(t));
                            break;
                        }
                        // ---- SQL by content: any string literal that is a SQL statement, whatever carries it ----
                        case LiteralExpressionSyntax lit when lit.IsKind(SyntaxKind.StringLiteralExpression) && SqlStart.IsMatch(lit.Token.ValueText):
                            AddSqlText("literal", lit, lit.Token.ValueText); break;
                        case InterpolatedStringExpressionSyntax ist when SqlStart.IsMatch(string.Concat(ist.Contents.OfType<InterpolatedStringTextSyntax>().Select(t => t.TextToken.ValueText))):
                            AddSqlText("literal-interpolated", ist, string.Concat(ist.Contents.Select(c => c is InterpolatedStringTextSyntax tx ? tx.TextToken.ValueText : "{" + ((InterpolationSyntax)c).Expression + "}"))); break;
                        case ObjectCreationExpressionSyntax oc when model.GetTypeInfo(oc).Type?.Name is "NpgsqlCommand" or "NpgsqlBatchCommand" && oc.ArgumentList?.Arguments.FirstOrDefault()?.Expression is { } cmdArg:
                            AddSql("NpgsqlCommand", cmdArg); break;
                    }
                }

                void AddSqlText(string sub, SyntaxNode at, string sql)
                {
                    var verbs = Regex.Matches(sql.ToUpperInvariant(), @"\b(INSERT|UPDATE|DELETE|CASE|SUM|COALESCE|GREATEST|LEAST)\b").Select(m => m.Value).Distinct();
                    Add("sql", $"{sub}::{string.Join('+', verbs)}", at, [], sql: sql.Trim());
                }

                void AddSql(string via, ExpressionSyntax arg)
                {
                    // literals are already captured by content; only record SQL the census cannot read as text
                    if (arg is LiteralExpressionSyntax or InterpolatedStringExpressionSyntax) return;
                    var constant = model.GetConstantValue(arg);
                    string sql; string sub;
                    if (constant.HasValue && constant.Value is string cs) { sql = cs; sub = "static"; }
                    else if (arg is InterpolatedStringExpressionSyntax ise) { sql = string.Concat(ise.Contents.OfType<InterpolatedStringTextSyntax>().Select(t => t.TextToken.ValueText)) + " {params}"; sub = "static-parameterized"; }
                    else if (model.GetSymbolInfo(arg).Symbol is ILocalSymbol or IFieldSymbol && model.GetSymbolInfo(arg).Symbol is IFieldSymbol { HasConstantValue: true } f) { sql = (string)f.ConstantValue!; sub = "static"; }
                    else { sql = arg.ToString(); sub = "dynamic"; }
                    var verbs = Regex.Matches(sql.ToUpperInvariant(), @"\b(INSERT|UPDATE|DELETE|CASE|SUM|COALESCE|GREATEST|LEAST)\b").Select(m => m.Value).Distinct();
                    Add("sql", $"{sub}:{via}:{string.Join('+', verbs)}", arg, [], sql: sql.Trim());
                }
            }
        }

        // ---------- outputs ----------
        var jo = new JsonSerializerOptions { WriteIndented = false };
        File.WriteAllLines(Path.Combine(root, "map/facts/logic-sites.jsonl"), sites.Select(s => JsonSerializer.Serialize(s, jo)));

        File.WriteAllLines(Path.Combine(root, "map/facts/business-types.jsonl"), types.OrderBy(k => k.Key, StringComparer.Ordinal).Select(k => JsonSerializer.Serialize(k.Value, jo)));
        string[] kinds = ["decision", "mapping-guard", "calculation", "write", "init", "call", "bulk-update", "sql", "blind-spot"];
        var csv = new List<string> { "module,layer," + string.Join(',', kinds) + ",total" };
        foreach (var g in sites.GroupBy(s => (s.module, s.layer)).OrderBy(g => g.Key.module).ThenBy(g => g.Key.layer))
            csv.Add($"{g.Key.module},{g.Key.layer}," + string.Join(',', kinds.Select(k => g.Count(s => s.kind == k))) + $",{g.Count()}");
        File.WriteAllLines(Path.Combine(root, "map/derived/logic-by-layer.csv"), csv);

        // Every writer of every business field, and whether it writes from inside the owning class.
        var writers = sites.Where(s => s.kind is "write" or "init" && s.writes is not null)
            .GroupBy(s => s.writes!)
            .OrderBy(g => g.Key, StringComparer.Ordinal)
            .Select(g =>
            {
                var owner = g.Key[..g.Key.LastIndexOf('.')];
                return new
                {
                    field = g.Key,
                    writers = g.Select(s => new
                    {
                        site = s.id, s.member, s.module, s.layer, s.file, s.line, s.kind,
                        relation = owner.EndsWith("." + s.containingType) || owner == s.containingType ? "internal"
                                 : s.file.Contains("/Mirror/") || s.file.Contains("/Sync/") ? "mirror"
                                 : s.file.Contains("/Infrastructure/Persistence/") ? "mapping"
                                 : "external"
                    }).ToArray()
                };
            });
        File.WriteAllLines(Path.Combine(root, "map/derived/field-writers.jsonl"), writers.Select(w => JsonSerializer.Serialize(w, jo)));

        Console.WriteLine($"sites: {sites.Count}");
        foreach (var k in kinds) Console.WriteLine($"  {k,-12} {sites.Count(s => s.kind == k)}");
    }
}
