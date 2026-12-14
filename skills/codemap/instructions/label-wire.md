# label-wire: one entry per port method, in a strict form

The one place a model writes words that appear on a wire. Ruled by Carter, 2026-12-11: write it like an entry in the
graph, "this method takes X and gives Y, or changes Z", in a fixed syntax, linked to the real name in the code.

Input: one method of a port, exactly as it is in the code: its name, its signature, and its doc comment if it has one.
Output: one entry with these fields, and nothing else.

    takes:    [{thing, params}]  a plain name for what is handed over, and the parameter or parameters it stands for.
                                 Every parameter appears exactly once, except the cancellation token. [] when the
                                 method takes nothing.
    gives:    [{thing, parts}]   a plain name for what comes back, and the part it stands for: `value` for a single
                                 return, or the element names of a returned tuple. Every part appears exactly once.
                                 [] only when the method returns nothing.
    changes:  thing | null       what the comment or the method name says is different afterwards; null when the code
                                 does not say

Rendered, always in this order:   takes <a, b> → gives <x, y>     or     takes <a, b> → changes <z>[, gives <x>]
`takes nothing` when takes is empty; `gives nothing` when both gives and changes are empty.

Rules
- A label may name things. It may not drop one or invent one. One thing may stand for several parameters (`range of
  days` for `from` and `to`); a parameter may not be left out because it looks minor (`who`, `only`, `commit`).
- A number comes back: say `a number`, unless the comment says what it counts. It is still something that comes back.
- Use the words of the parameters, the types and the comment. Add no fact that is not there.
- Name things. No reasons, no "so that", nothing about what the module is for.
- Do not write `kind`, `from`, `to`, `file`, `line` or `signature`: they are copied from the facts. When the facts
  say the call changes something and the code names no change, leave `changes` null and set `doubt: facts say it
  changes something, the code does not say what`.
- `text` is produced by the rendering above from the fields, never written by hand.
- `basis`: `comment` when a doc comment was read, `name and types` when there was none (a weaker reading).

The check: `python3 tools/mapper.model/label_check.py` compares every entry with the method's signature in the facts
and fails when a parameter or a returned part is not covered exactly once, when kind or destination differ from the
facts, or when the text is not the rendering. Needs no judgment. Found necessary on 2026-12-11, when reading the code
showed 8 of 20 hand-checked labels had dropped something the method takes or returns.
