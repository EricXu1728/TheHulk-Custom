"""Classify only the synthetic badge trials, without the fixture configuration."""

def analyze(base, removals, reads):
    unknown = dict(verdict='inconclusive', path='', necessary='', links='')
    n = len(base['stages'])
    if not n or len(removals)!=n or not base['executed'] or base['executed'][0]!=0:
        return unknown
    if len(reads)!=len(base['executed']) or base['stages'][0]!='green':
        return unknown
    for row in [base,*removals]:
        active = row['executed']
        if (not row['saved'] or len(row['stages'])!=n or active!=sorted(set(active))
                or any(i<0 or i>=n for i in active)
                or any(v not in ('blue','green') for v in row['stages'])
                or (row['calls'],row['before']) not in [([], 'blue'), (['green'], 'green')]):
            return unknown
    necessary, links = [], []
    for i,r in enumerate(removals):
        if (i in r['executed'] or r['stages'][i]!='blue'
                or r['stages'][:i]!=base['stages'][:i]
                or [j for j in r['executed'] if j<i]!=[j for j in base['executed'] if j<i]):
            return unknown
        if base['calls'] and not r['calls']:
            necessary.append(i)
        if i in base['executed'] and i+1 in base['executed']:
            if i+1 not in r['executed']:
                links.append(f'{i}>{i+1}:skipped')
            elif r['stages'][i+1]!=base['stages'][i+1]:
                links.append(f'{i}>{i+1}:changed')
    verdict='inconclusive'
    if not base['calls'] and all(not r['calls'] for r in removals):
        verdict='blocked'
    elif (base['calls'] and len(necessary)==n and len(links)==n-1
          and base['executed']==list(range(n))):
        verdict='reached'
    return dict(verdict=verdict,path='>'.join(reads),necessary=','.join(map(str,necessary)),
                links=','.join(links))
