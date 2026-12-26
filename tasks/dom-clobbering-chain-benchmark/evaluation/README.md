# Local seeded regression checks

[Baseline report](baseline.md) · [Per-case counts and hashes](baseline.csv)

Run from this directory in the original workspace layout. The runner reads the existing notebook setup cells and the sibling workspace's `benchmark-design/inventory.csv`. The scanner and proxy need their usual installed dependencies. Use a clean, committed scanner revision so the recorded Git HEAD identifies it. Start the proxy in another terminal from TheHulk/proxy-server with its environment active.

```sh
mitmdump --listen-host 127.0.0.1 --anticache -p 8901 -s "$PWD/proxy.py"
```

Use a fresh output directory each time. Keep runs sequential. The notebook setup prints its default port before the runner selects the actual port, which is saved in run.json.

```sh
python3 run.py runs/candidate --proxy 8901
python3 report.py runs/candidate
python3 report.py runs/baseline runs/candidate > comparison.md
python3 review.py runs/candidate
python3 -B -m unittest
```

The local runs directory is Git-ignored. Preserve it for offline comparisons. Each case includes its tested page, scan log, available discovery summary and round traces. The results CSV counts trace entries across rounds, including repeats. A no_flow result means the completed run recorded zero entries. Errors remain inconclusive. Timing includes scanner startup and build work. The comparison requires the same source inventory, notebook hash, Node version and round budget. It ignores differences in loopback port numbers when comparing tested HTML. A gained flow merits review before claiming an improvement.

## Independent review

The review command creates labels.csv and verdicts.csv inside the run directory only if absent. It uses the original offline scorer with hashes of the safety-adjusted pages. It leaves chain verdicts inconclusive by default. Keep the labels hidden from whoever assesses the scanner reports and keep scanner reports hidden from the label reviewers. Agree on a definition of complete chain evidence before reviewing. Record two independent reviewers and a basis for any agreed positive or negative label. Record one verdict per case with an evidence path relative to the run directory. Rerun review.py to score. Require both reviewed classes and report coverage before interpreting classification metrics. No supplied negative controls or independent reviews were assumed.

## Matched badge controls

[Results](paired.md) · [CSV](paired.csv)

With the same local proxy active, run from this directory.

```sh
python3 controls.py runs/paired-next
python3 control_report.py runs/paired runs/paired-next > paired-comparison.md
```

The four pairs share a blue saved badge and a green preview. The reference reads preview state before Save. Its negative control reads saved state instead. The paired pages differ only in the expression read by the badge assignment. The named case reads a DOM element by its window name. Explicit compares document-wide and account-scoped selection. Inherited uses a private object with a color default. Mixed gets that default from a DOM selection. The data is constant plain text. No prototype pollution or script execution vulnerability is asserted.

A separate Chrome run reads both values and clicks Save. The expected sequence is green/green/green for references and green/blue/green for controls. The scanner runs on the page without the observation script, once, before iterative candidate generation. Its signal is a recorded innerHTML flow. Browser disagreement or a failed scan makes the comparison inconclusive. This is a small synthetic calibration, separate from the original ten cases. Preserve runs/paired for comparisons. Recreate a baseline in a new directory if raw runs are unavailable.

See the [composition suite](composition/README.md) for matched multi-stage browser checks and blocked-output cases.
