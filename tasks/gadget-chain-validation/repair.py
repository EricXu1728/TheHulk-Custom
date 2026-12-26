"""Reviewed edits for the benchmark-design workflow revision only."""
import difflib
import hashlib
import shutil

REVISION = '8ddf82ff2998f0d778c96126ae2f1292fbb31bc1f0bd6623c254faa9926849db'
RULES = {
    'search': ("if (stale && mode === 'guarded')", "if (stale && mode !== 'separate')",
               'Only the latest search may update the result', 'temporal'),
    'cart': ("if (mode === 'guarded') controller", "if (mode !== 'separate') controller",
             'A click increments the cart once', 'control'),
    'list': ("if (mode === 'guarded') view.append", "if (mode !== 'separate') view.append",
             'Reordering preserves the selected item', 'state'),
    'editor': ("      if (mode === 'shared') field.setAttribute('value',field.value)\n", '',
               'Cancel restores the saved value', 'data')
}


def propose(source, families):
    if hashlib.sha256(source.encode()).hexdigest() != REVISION:
        return None
    for family in sorted(families):
        if family not in RULES:
            return None
        old, new, *_ = RULES[family]
        if source.count(old) != 1:
            return None
        source = source.replace(old, new)
    return source


def repair(out, rows, read, invoke, write, ui_results):
    labels = read(out/'ui/workflows.csv')
    findings = [r for r in rows if r['suite']=='workflows' and r['observed']=='violated']
    families = {r['family'] for r in findings}
    result = dict(findings=[r['id'] for r in findings], status='abstained',
                  properties={k:RULES[k][2] for k in families if k in RULES})
    source = (out/'ui/workflows.html').read_text()
    candidate = propose(source, families)
    if not families or not candidate or not all(r['passed'] for r in rows if r['suite']=='workflows'):
        return result
    work = out/'patched'
    work.mkdir()
    for name in ('pilot.py','runs.csv'):
        shutil.copyfile(out/'ui'/name,work/name)
    (work/'workflows.html').write_text(candidate)
    (out/'remediation.diff').write_text(''.join(difflib.unified_diff(
        source.splitlines(True),candidate.splitlines(True),'ui/workflows.html','patched/workflows.html')))
    for label in labels:
        label.update(expected='preserved', predicted=label['required'])
    write(work/'workflows.csv',labels)
    code = invoke(work/'pilot.py',['--workflows'],out/'repair.log')
    trials = read(work/'workflow-runs.csv')
    checks = ui_results('patched',labels,trials)
    write(out/'patched.csv',checks)
    regressions = {t['id'] for t in trials if t['normal_behavior']=='False'}
    regressions.update(r['id'] for r in checks if r['observed']=='violated' and r['id'] not in result['findings'])
    passed = {r['id'] for r in checks if r['passed']}
    return dict(result, status='verified' if not code and len(passed)==len(labels) else 'unverified',
                passed=len(passed), cases=len(labels), regressions=sorted(regressions),
                resolved=sorted(passed.intersection(result['findings'])),
                consistent=sum(r['observed']!='inconclusive' for r in checks),
                revision=hashlib.sha256(candidate.encode()).hexdigest())
