# Reviewing interactions on a recorded flow

[Baseline](interaction-baseline/report.md) · [Blank annotation sheet](interaction-baseline/review-template.csv) · [Decisions](interaction-baseline/decisions.csv)

The unit of review is one tested page and one specified set of mechanisms.
A joint assessment requires evidence that every mechanism in that set
contributed to the **same** documented flow. A page with several unrelated
events does not meet that criterion. The four scopes overlap. No ordering,
execution, exploitability or distinct vulnerability count follows from them.

## Definitions for reviewers

| Column | Evidence required for documented | Insufficient by itself |
|---|---|---|
| script_gadget | Existing application code interprets influenced content in the reviewed behavior | A script-related destination label |
| dom_clobbering | A DOM named property displaced an intended application binding | A window read |
| prototype_pollution | An unintended change to a prototype affected inherited state | Ordinary prototype inheritance |

Use distinct documented operations. Assigning multiple names to one read
does not establish composition. Use only previously authorized evidence.
The snapshot omits underlying operation semantics, concrete values and
causal controls. It cannot supply these annotations alone.

## Protocol

From this directory run `python3 -B interactions.py ../runs/scopes` to
generate an empty sheet bound to the frozen snapshot. Give two independent
reviewers separate copies. Keep their assessments blind to one another.
Do not change the first four columns. Use a reviewer ID and the zero-based
record_index in the case's records array in snapshot/observations.json.
An index identifies one entry even if adjacent entries look identical.
For each in-scope mechanism enter documented only if supported, otherwise
unknown. Leave unrelated columns blank. Record a primary reference in
basis and a distinct matched comparison reference in control_basis. Use
opaque document IDs without raw payloads, secrets or personal information.

* joint requires evidence all listed mechanisms contributed to that record,
  supported by matched controls establishing each contribution.
* coexisting requires documented presence and controls establishing that
  the mechanisms were independent for that record.
* interrupted requires a documented break in the proposed dependency and
  a matched comparison. Bind to the observed reference record.
* unknown covers unresolved attribution, missing controls and disagreements.

Run `python3 -B interactions.py ../runs/consensus --reviews a.csv b.csv`.
The command checks IDs, hashes, reference fields and agreement. It cannot
verify the contents of references or reviewer independence. Keep the input
sheets for audit. The report assesses one nominated record per scope and
page, not every possible interaction. A pending result is not a negative.
This tool does not infer chains from raw traces or search websites.
