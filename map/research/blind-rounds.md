# Blind reader rounds

Protocol (d030): a reader with no access to the code or the map's data looks at the sheets and must say what the
system does, how it works, and what the drawing's own rules are. Scores are the reader's own, 1 to 10.
Known limit: the reader's session is handed this repo's CLAUDE.md by the harness (company name, ION, QuickBooks), so
the "what" score is not fully blind. The "how" score and the reading of the drawing's rules are not affected by it.

| round | sheet | reader could | what | how | stranger |
|---|---|---|---|---|---|
| 1 | plant floor, with the model's descriptions | look at 7 screenshots | 7 | 3 | 2 |
| 2 | facts only, wires laid out by ELK | pan, zoom, hover | 7 | 4 | 2 |
| 3 | the board (d026), system + one module down | pan, zoom, hover, open a module | 7 | 5 | 2 |
| 4 | the board with call points (d029) + step sheets (d028) | the same, and open machines and classes | 8 | 6 | 2 |

## Round 1 (2026-12-10)
Read the purpose off the model's one-line plates, not the structure. Could not follow one wire. Ruled out by Carter:
descriptions are cheating; names and labels of kinds are allowed.

## Round 2 (2026-12-10)
With descriptions gone it still named all 10 modules (6 with high confidence) from table names, route names, job
schedules and hover lists. Failed on: order (rebuilt from tooltips), about 25 long parallel wires, a sheet too wide to
read, motion read as noise. Found two errors in the facts: a module box listed tables it does not own; one port sat on
four wires (fixed: d025).

## Round 3 (2026-12-11)
Read the drawing's rules back correctly (up/down, box/bar, plate, colours, strips), most from the legend and notes.
Structure clear; sequence absent ("the drawing shows who calls whom, never sequence").
Found: numbers did not add up between layers (a method reached by two machines counted twice; fixed by counting call
points, d029); every port call repeated under "(no port)" (a double count in factory_facts.py, fixed); the top module
drawn widest looked biggest (fixed: normal box on a beam); "changes" orange and "reaches into tables" red too alike
(fixed: solid dark red for writes, dashed outline for reads); a line through a bar it does not use looked like a use
(fixed: dotted where it passes behind); modules with no work classes opened to an empty sheet (fixed: one box per
caller); Support marked "used by none" while Comms reads its tables (fixed: note on the box).
Asked for and not given: one sentence of purpose per module, who the people are, the order of events for one customer
or one month, what data moves, which red reaches are known debt.

## Round 4 (2026-12-11)
Walked two flows end to end and cited the sheet for each step: visit to money (Ion's daily pulls, Operations records
visits, Billing prices and closes the month, IssueBills, SendInvoice, CollectInvoice with its Done / Declined / Stale
branches) and lead to serviced customer (take in leads, follow up, ConfirmPayment, the 3-minute onboarding-finish job,
BeginMaintenance). The steps inside a class came from the step sheets; the order ACROSS modules was still the
reader's reconstruction ("no sheet shows it").
Checked the roll-up itself: Billing to Qbo ?38 !8 and Operations to IonService ?40 !4 both add up from the module
sheet. Table reaches did not (system: Billing writes 10 of Ion's tables; inside: 6). Fixed after the round: tables of
other modules are attributed to the class that contains the access, the remainder sits in "(the rest)", and
rollup_check.py now checks it.
Also found, and still open:
- ? and ! on work classes and on aggregate methods were wrong often enough to distrust (PauseAgreement shown as only
  asking). Partly fixed: a work class now counts as changing when its trace reaches a repository save or an aggregate
  method that assigns its own fields; aggregate methods that cannot be told are drawn neutral, not as asks. The real
  fix is the pending instrument for writes through EF and for methods that change collections.
- "(the rest)" carries the heaviest traffic (30 of 40 Operations to IonService asks). Those are classes a route, command
  or job calls directly that the kinds step does not call application-service or query-handler. Candidate rule: a
  work class is the first class of the module an entry reaches, whatever its kind.
- "Bar: is driven" reads as passive, yet Ion and Accounts have their own commands and timed jobs.
- Same line weight for 1 call point and 46; full-width bars make an empty module look as large as a full one.
- No actors, no order of events across modules, no data carried by a call, no mark for which table reaches are intended.
- A stranger still scores 2: the vocabulary (aggregate, port, work class) is the code's own.
Suggested by the reader and worth trying: a scenario thread pinned through system, machine, class and steps; an actor
row above the strips; a 24-hour strip for timed jobs; "follow one thing" (for example Invoice) dimming everything else.
