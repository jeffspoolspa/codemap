#!/usr/bin/env python3
"""D17. The projects of the codebase, read off the build files. Nothing is traced and nothing is matched by name.

A project file says what the build produces from that project:
  runnable   a program that can be started: OutputType Exe or WinExe, or an SDK whose default is a program
             (Microsoft.NET.Sdk.Web, Microsoft.NET.Sdk.Worker) with no OutputType saying otherwise
  library    everything else: code that only runs when a runnable project loads it
and which other projects it may use (ProjectReference).

A host is a runnable project. It sits above the projects it references: it starts them, and none of them can start
without it. A codebase can have several hosts, or none.

  python3 tools/mapper.model/projects_facts.py [folder, default src]   -> map/facts/projects.json
"""
import json, os, re, sys
R = os.getcwd(); base = sys.argv[1] if len(sys.argv) > 1 else 'src'
PROGRAM_SDKS = {'Microsoft.NET.Sdk.Web', 'Microsoft.NET.Sdk.Worker'}
out = []
for root, dirs, files in os.walk(os.path.join(R, base)):
    dirs[:] = sorted(d for d in dirs if d not in ('bin', 'obj'))
    for f in sorted(files):
        if not f.endswith('.csproj'): continue
        p = os.path.join(root, f); s = open(p, encoding='utf-8-sig').read()
        sdk = (re.search(r'<Project[^>]*\bSdk="([^"]+)"', s) or [None, None])[1]
        ot = (re.search(r'<OutputType>\s*([^<\s]+)\s*</OutputType>', s) or [None, None])[1]
        refs = sorted({os.path.splitext(os.path.basename(x.replace('\\', '/')))[0] for x in re.findall(r'<ProjectReference[^>]*Include="([^"]+)"', s)})
        runnable = (ot or '').lower() in ('exe', 'winexe') or (ot is None and sdk in PROGRAM_SDKS)
        out.append({'name': os.path.splitext(f)[0], 'file': os.path.relpath(p, R).replace(os.sep, '/'), 'sdk': sdk, 'outputType': ot,
                    'runnable': runnable, 'references': refs})
names = {p['name'] for p in out}
for p in out: p['referenced_by'] = sorted(q['name'] for q in out if p['name'] in q['references'])
json.dump({'projects': out, 'hosts': sorted(p['name'] for p in out if p['runnable'])}, open(os.path.join(R, 'map/facts/projects.json'), 'w'), indent=1, sort_keys=True)
print('projects', len(out), '| hosts', [p['name'] for p in out if p['runnable']], '| a host some project references:', [p['name'] for p in out if p['runnable'] and p['referenced_by']])
