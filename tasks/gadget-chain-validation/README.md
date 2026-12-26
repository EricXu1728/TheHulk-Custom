**Start with the [offline security evidence review](security/README.md)** for recorded flows and disclosure metadata. The synthetic suites below are separate calibration experiments.

# Local composition and repair validation

Run from this directory with Python 3.10+ and google-chrome on Linux.
Keep the sibling benchmark-design checkout in the workspace. Use a fresh
output path. Chrome needs permission to create local sockets and temporary
profiles. A SIGTRAP in Crashpad prevented the original sandboxed run.
The reviewed run used normal Chrome sandboxing outside the command sandbox.

```sh
python3 -B -m unittest test_validation.Validation
python3 -B validate.py runs/new
python3 -B audit.py runs/new
python3 -B -m unittest test_validation.Integration
```

The integration test launches Chrome. The audit requires a complete verified
run and the matching original manifest. Keep the entire run for independent
review. A nonzero validator exit means the experiment did not fully pass.
Check driver logs before interpreting unknowns. Missing trial reports,
incomplete repetitions and inconsistent outcomes cannot establish safety.
Invalid inventories can stop processing. No external sites are inputs.

## Model and evidence

A gadget is a distinct application operation with one or more mechanism
tags. A composition is an ordered path of at least two operations ending
in a specified property violation. Each adjacent edge needs intervention
evidence. For the badge fixture each operation must also be necessary for
the final write. A single read is individual. Repeating one mechanism is
homogeneous and using distinct mechanisms is heterogeneous. Merely running
two operations does not establish a dependency.

Named access resolves an implicit DOM property. Explicit access queries
nodes. Form access resolves fields and can also be explicit DOM access.
Inherited reads traverse object prototypes. Script interpretation of DOM
values can overlap DOM reads. CSS-dependent behavior and script interpretation
are taxonomy entries without dedicated trials. The badge benchmark uses
one primary tag per operation.

Data edges change a consumed value, control edges change execution, state
edges use shared storage and temporal edges depend on ordering. The manifest
calls deferred execution deferred. Changed values alone cannot distinguish
data, state and temporal edges. Their types come from reviewed fixture design.
Guarded and independent outputs may give identical observations. Their
variant labels describe the experimental setup.

Each evidence.json record identifies a suite, case, family, group, source,
property, dependency, split, variant, expected outcome, observation and
repeatability. Join to environment.json by source and suite for revision
hashes. UI trials retain raw values and build identifiers. Badge trial_index
is zero-based in each composition/evidence-N.json file and connects baseline
stages to removals. Confidence measures repeatability only. Cases and groups
are also CSV. report.md lists comparisons and summary.json includes errors,
metrics, driver wall times and maximum child RSS on Linux, not aggregate
browser memory. Rates exclude unknown predictions except coverage. Zero
denominators yield null. Link agreement checks changed versus skipped on
positive paths. The audit checks the first non-green stage against each
documented interruption, including cuts after only one active stage.

## Provenance and limits

The contributor's benchmark-design pilot.py, HTML and CSV annotations
are copied unchanged for baseline execution. UI observations compare
actual values with required invariants before scoring against expected
labels. The existing composition/detector uses fixture-provided removals
before joining manifest labels. The cooccurrence comparator flags any
observed read, including individual reads, on the same conclusive cases.
Historical scanner reports remain separate. Scanner flow counts do not
establish the UI properties measured here.

The repair task follows the auto-patch copy, diff and verify approach
with separate rules pinned to the reviewed workflows.html digest. It
activates existing guards or removes a draft write. Only observed failing
families are edited. Original inputs, functional checks and required values
stay fixed. The patched oracle expects preservation for every case.
Inspect remediation.diff, patched.csv and patched/workflow-runs.csv.
Unknown revisions abstain. No changes are deployed.

The reviewed snapshots record 588 baseline cases and one accepted repair
batch out of one attempted. No abstentions or driver failures occurred.
Four batch timings do not measure scaling. The Git ID identifies the base
checkout. Hashes capture uncommitted runner inputs. The offline audit and
integration test were added after the recorded run. Raw runs are ignored
by Git. These synthetic results do not confirm vulnerabilities. All UI
labels are development data. Independent held-out applications, real
revision pairs, additional browser engines and size sweeps remain untested.

## Standalone evidence review

From this directory, replay the existing synthetic badge classifier without
Chrome, repair rules or new observations. Choose a new output directory.

```sh
python3 -B evidence_review.py runs/reviewed/composition runs/review-copy
python3 -B -m unittest test_evidence_review test_validation.Validation
```

The review requires three complete profiles and matching archived predictions.
It checks each trial against the reference implementation and requires exact
agreement of the full observations across profiles, ignoring JSON key order.
It can only withhold a verdict. A missing profile or wrong inventory length
invalidates the batch because the original arrays use positional indexing.
Use the matching manifest revision. A consistent permutation of all inputs
cannot be detected reliably. The failed initial development run under
runs/blind-review is superseded by runs/replay.

Read decisions.json for per-case reasons and ambiguities.json for groups of
identical observations with different annotations. Only consistent cases
enter the grouping. Annotations are joined after grouping. Ambiguity counts
are overlapping counts of cases, not counts of errors. The mode field
describes the fixture variant, edge the declared dependency type, path the
entire configured sequence including unexecuted steps, and expected the
binary badge outcome. A nonzero exit indicates withheld or mismatched
verdicts. Ambiguity alone does not invalidate a binary verdict.

The reviewed run produced 164 distinct observations across 444 cases.
All binary outcomes agreed within groups. For example named-none-guard and
named-none-other have identical observations despite distinct output logic.
The saved evidence cannot establish which explanation applies in such pairs.
Distinct records are not necessarily independent samples. The comparison
does not establish generalization, vulnerability discovery or research priority.
See reviewed-ambiguity.json for the aggregate counts.

## Mixed dependency and evidence stress tests

Run `python3 -B stress.py runs/mixed-new` with a fresh directory and Chrome.
Run `python3 -B -m unittest test_stress` without Chrome. The runner adapts
the local badge page in memory. Each transition now has its own edge type.
The state write uses the outgoing edge and the state read uses the incoming
edge. No original fixture or detector files are edited.

The 216 browser cases cross lengths 5, 8 and 16 with repeated, alternating
and rotating widget types, four rotations of the four transition types and
six variants (linked, guard, other, first/middle/last cut). The final ID
component is the cut index, -1 for no cut. clean.csv requires the expected
badge outcome, blue after each removal before save, working explicit saves
and consistent classification across three profiles. The oracle is derived
from the fixture design. It does not measure edge type inference.

faults.csv contains 12 offline mutations per case. single records the raw
classifier on the altered profile. reviewed combines two original profiles
with the altered third. common repeats the identical alteration across all
three. The common experiment simulates systematic recording errors.
The summary exit check covers clean failures and single-profile faults
missed by review. Raw exceptions and common-mode limitations are diagnostic.
The runner catches classifier exceptions as error for measurement.

See mixed-summary.json for recorded counts. Missing before and null stages
each triggered 216 raw exceptions. A valid but incorrect read name repeated
in all profiles went undetected in 216 cases. This affects attribution even
when the badge outcome stays correct. Mutations are dependent on the original
browser cases and do not count as new independent application samples.

## Localhost walkthrough

Run `python3 -B localhost_demo.py runs/http-new` from this directory with
a fresh output path. The command starts a temporary 127.0.0.1 server,
prints its URL, loads only the generated badge fixture with three fresh
Chrome profiles and stops the server. No proxy or separate site is needed.
Open report.json in the output directory. Each results entry has predictions
and trials in profile order. Compare trials[0].base.before with the three
removals' before fields. The linked variant changes the saved badge before
Save. Guard, other destination and cut controls should leave it blue.
Every trial also checks explicit Save. A successful exit means the observed
verdicts matched the four expectations, including the intentional violation.
The ephemeral URL expires on completion. badge.html is retained for review.
This demonstrates HTTP transport for fixture testing only. By default it takes no
external URL and cannot assess a separately hosted application.

### Replay a benchmark from a URL

In this directory, start a server in one terminal (generate runs/localhost-demo
first with the walkthrough if absent).

    python3 -m http.server 8080 --bind 127.0.0.1 --directory runs/localhost-demo

In a second terminal in this directory run

    python3 -B localhost_demo.py runs/url-test --url http://localhost:8080/badge.html

Use a new output path each time. Only localhost and 127.0.0.1 over HTTP are
accepted. One direct GET retrieves the exact four-case fixture. Redirects,
unavailable sources and changed pages return exit 2 and an inconclusive
report. Chrome loads the verified snapshot on a separate temporary origin.
The report records source_url and the replay url. This does not test the
original server's headers, cookies, or other pages. Stop the source server
with Ctrl+C. Run tests with python3 -B -m unittest test_url.
