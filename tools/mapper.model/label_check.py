#!/usr/bin/env python3
"""The label rule: a wire label may name things; it may not drop one or invent one. Fails (exit 1) when it does.

A label is the one place a model writes words onto a wire (skills/codemap/instructions/label-wire.md). Everything
this check compares it with comes from the facts, so the check needs no judgment:

  1. The entry's id is a method in the code, and its file, line and signature are that method's (elements.jsonl).
  2. `takes` covers every parameter exactly once, except plumbing (the cancellation token). Nothing sent is dropped,
     nothing is named that is not sent.
  3. `gives` covers every part of what comes back exactly once: each element of a returned tuple, or `value` for a
     single return. It is empty only when the method returns nothing.
  4. `kind`, `from` and `to` are what the facts say (factory-facts conveyors). When the facts give one method more
     than one destination, that is printed as a note: the label cannot settle it.
  5. `text` is the fixed rendering of the fields, so the words drawn are the words checked.

  python3 tools/mapper.model/label_check.py [map/model/wire-labels.yaml]
"""
import json, sys, collections, yaml

PLUMBING = ('CancellationToken',)
NOTHING = ('Task', 'ValueTask', 'void')


def split_top(s):
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch in '<([': depth += 1
        elif ch in '>)]': depth -= 1
        if ch == ',' and depth == 0: out.append(cur.strip()); cur = ''
        else: cur += ch
    if cur.strip(): out.append(cur.strip())
    return out


def cut_default(p):
    depth = 0
    for i, ch in enumerate(p):
        if ch in '<([': depth += 1
        elif ch in '>)]': depth -= 1
        elif ch == '=' and depth == 0: return p[:i].strip()
    return p


def last_word(p):
    depth = 0
    for i in range(len(p) - 1, -1, -1):
        ch = p[i]
        if ch in '>)]': depth += 1
        elif ch in '<([': depth -= 1
        elif ch == ' ' and depth == 0: return p[:i].strip(), p[i + 1:].strip()
    return p, ''


def read_signature(sig, name):
    """-> (parameter names that carry meaning, parts of what comes back)"""
    at = sig.index('.' + name + '(')
    head = sig[:at]; ret = head[:head.rindex(' ')].strip()
    params = []
    for p in split_top(sig[at + len(name) + 2: sig.rindex(')')]):
        typ, nm = last_word(cut_default(p))
        if not typ.endswith(PLUMBING): params.append(nm)
    for wrap in ('Task<', 'ValueTask<'):
        if ret.startswith(wrap) and ret.endswith('>'): ret = ret[len(wrap):-1].strip()
    if ret in NOTHING: return params, []
    body = ret.rstrip('?')
    if body.startswith('(') and body.endswith(')'):
        parts = []
        for i, el in enumerate(split_top(body[1:-1])):
            typ, nm = last_word(el)
            parts.append(nm if nm else f'item{i + 1}')
        return params, parts
    return params, ['value']


def render(e):
    takes = ', '.join(t['thing'] for t in e['takes']) or 'nothing'
    gives = ', '.join(g['thing'] for g in e['gives'])
    if e.get('changes'): return f"takes {takes} → changes {e['changes']}" + (f", gives {gives}" if gives else '')
    return f"takes {takes} → gives {gives or 'nothing'}"


def check(doc, members, facts):
    bad, notes = [], []
    for e in doc['labels']:
        who = e.get('code', e.get('id', '?'))
        m = members.get(e.get('id'))
        if not m: bad.append(f"{who}: id is not a method in the code"); continue
        if e.get('file') != m['file'] or e.get('line') != m['start']:
            bad.append(f"{who}: file and line are {m['file']}:{m['start']} in the code, the entry says {e.get('file')}:{e.get('line')}")
        if e.get('signature') != m['signature']: bad.append(f"{who}: signature is not the one in the code")
        params, parts = read_signature(m['signature'], m['name'])
        if not isinstance(e.get('takes'), list) or not isinstance(e.get('gives'), list) \
                or any(not isinstance(x, dict) for x in e['takes'] + e['gives']):
            bad.append(f"{who}: takes and gives must each be a list that says which parameter or part every thing is"); continue
        named = collections.Counter(p for t in e['takes'] for p in t['params'])
        if set(named) != set(params) or any(n > 1 for n in named.values()):
            bad.append(f"{who}: takes covers {sorted(named.elements())}, the method takes {params}")
        back = collections.Counter(p for g in e['gives'] for p in g['parts'])
        if set(back) != set(parts) or any(n > 1 for n in back.values()):
            bad.append(f"{who}: gives covers {sorted(back.elements())}, the method returns {parts or 'nothing'}")
        port = e['code'].split('.')[0]
        said = facts.get((e['from'], port, m['name']), set())
        if not said: notes.append(f"{who}: the facts hold no wire for this method; kind and destination are unchecked")
        else:
            if e['kind'] not in {k for _, k in said}: bad.append(f"{who}: kind is {sorted({k for _, k in said})} in the facts, the entry says {e['kind']}")
            if e['to'] not in {o for o, _ in said}: bad.append(f"{who}: goes to {sorted({o for o, _ in said})} in the facts, the entry says {e['to']}")
            elif len({o for o, _ in said}) > 1: notes.append(f"{who}: the facts give it {len({o for o, _ in said})} destinations {sorted({o for o, _ in said})}; the entry says {e['to']}")
        if e.get('text') != render(e): bad.append(f"{who}: text is not the rendering of its fields: '{render(e)}'")
    return bad, notes


def load_facts():
    members = {}
    for line in open('map/model/elements.jsonl'):
        if '"level": "member"' in line:
            x = json.loads(line)
            if x.get('signature'): members[x['id']] = x
    facts = collections.defaultdict(set)
    for c in json.load(open('map/derived/factory-facts.json'))['conveyors']:
        for p in c['ports']:
            for mth in p['methods']: facts[(c['owner'], p['port'], mth['name'])].add((c['other'], mth['kind']))
    return members, facts


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'map/model/wire-labels.yaml'
    doc = yaml.safe_load(open(path)); members, facts = load_facts()
    bad, notes = check(doc, members, facts)
    for n in notes: print('note  ' + n)
    for b in bad: print('FAIL  ' + b)
    print(f"{len(doc['labels'])} labels, {len(bad)} failures, {len(notes)} notes" + ('' if bad else ': every label covers what its method takes and returns'))
    sys.exit(1 if bad else 0)
