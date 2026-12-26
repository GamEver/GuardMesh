"""Check published PHerc0139 measurements without access to any CT or mesh."""
import csv
import math
from collections import defaultdict
from pathlib import Path


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def read(name):
    with Path(__file__).with_name('transfer-'+name+'.csv').open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def check():
    ids = {f'F{i:02}-{s}' for i in range(1,7) for s in ('crowded','gap')}
    groups = {'main': ('default','faces','stroke','core'), 'multi': ('clicks','core')}
    pairs = ids - {'F04-gap'}
    by_id = defaultdict(dict)
    for r in read('starts'):
        key, method = r['start'], r['method']
        here = by_id[key]
        require(key in ids and key[:3] == r['site'] and method not in here, key)
        require(int(r['main_pair']) == (key in pairs), key)
        n = lambda k: int(r[k])
        require(n('parent_damage') == n('outside') == 0 and n('cut') == n('hit') + n('extra'), key)
        require(n('required') > 0 and n('extra') >= 0 and
                n('required') - n('hit') == (key == 'F04-gap' and method == 'stroke'), key)
        require(0 <= n('outer_faces') <= n('lost_faces'), key)
        if method in ('faces','core'):
            require(n('outer_faces') == 0, key)
        if method in ('clicks','stroke'):
            steps = r['gestures'].split()
            require(all(len(g.split('/')) in (2,4) for g in steps), key)
            require((len(steps)==1 if method=='stroke' else
                     8<=len(steps)<=10 and n('brush')==1 and all(g.count('/')==1 for g in steps)), key)
        if method in ('clicks','core','stroke'):
            require(n('visible') == n('still') + n('lost') and
                    0 <= n('over_one') <= n('moved') <= n('still') and
                    0 < n('new_in_face') <= n('new_visible'), key)
            require(n('generations') == n('refilled') == n('marker_changes') == 0, key)
            if method == 'core':
                require(n('moved') == n('lost') == n('unsupported') == 0, key)
        else:
            require(not r['visible'], key)
        here[method] = r
    require(set(by_id) == ids, 'missing start')
    for key, methods in by_id.items():
        require(set(methods) == set(groups['main']+groups['multi']), key)
        require(len({(r['row'],r['column'],r['required']) for r in methods.values()}) == 1, key)
    require(sum(len(a['clicks']['gestures'].split()) for a in by_id.values()) == 108, 'click count')
    areas = defaultdict(dict)
    for a in read('regions'):
        g,m,t,s = a['group'],a['method'],int(a['tolerance']),a['site']
        bucket = areas[g,m,t]
        require(m in groups[g] and t in (3,4,5) and s not in bucket, (g,m,t,s))
        scope = pairs if g == 'main' else ids
        require(int(a['starts']) == sum(k[:3] == s for k in scope) > 0, s)
        require(0 <= float(a['outside_loss_mm2']) <= float(a['loss_mm2']) < math.inf, s)
        require(int(a['suspects_removed']) >= 0, s)
        if m in ('core','stroke','clicks'):
            require(0 <= float(a['after_mm2']) < math.inf and int(a['after_suspects']) >= 0, s)
        bucket[s]=a
    for group, expected, losses in (
            ('main',(223,157,80,14),(.226924,.200724,.182844,.146230)),
            ('multi',(10,18),(.204142,.193587))):
        scope = pairs if group == 'main' else ids
        for m,e,l in zip(groups[group],expected,losses,strict=True):
            rows = [by_id[k][m] for k in scope]
            require(sum(int(r['hit']) for r in rows) == (278 if group=='main' else 301), m)
            require(sum(int(r['extra']) for r in rows)==e, m)
            for t in (3,4,5):
                require(len(areas[group,m,t])==6, (group,m,t))
            loss = sum(float(r['loss_mm2']) for r in areas[group,m,4].values())
            require(round(loss,6)==l, (group,m,loss))
            print(group, m, len(rows), 'starts,', e, 'extras,', round(loss,6), 'mm² lost')


if __name__ == '__main__':
    check()
