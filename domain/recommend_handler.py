"""试听重排。业务写入与关联状态变更共享一个事务。"""

from domain.lineups import LineupsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'lineups'
COMMAND = 'recommend'
TITLE = '试听重排'
INPUTS = {
    'shelf': 'str',
    'surface': 'str',
    'topic': 'str',
    'quota': 'int',
}
OUTPUTS = ['scores', 'picks']


def apply(_u, body):
    shape(body, INPUTS)
    shelf = check('shelf', body['shelf'], str)
    surface = check('surface', body['surface'], str)
    topic = check('topic', body['topic'], str)
    quota = check('quota', body['quota'], int)
    one = _u.one
    rows = _u.rows

    curve = one('positions', surface)
    require(curve and 1 <= quota <= 20, 'unknown_shelf')
    require(quota <= len(curve['propensities']), 'unmeasured_slots')
    scores = {}
    for e in rows('episodes'):
        if e['topic'] != topic or not e['active']:
            continue
        weighted = 0.0
        total = 0
        for c in rows('cards'):
            if c['surface'] != surface or c['episode'] != e['episode'] or c['clip_rev'] != e['rev']:
                continue
            total += 1
            play = one('listens', c['card'])
            if play and play['engaged']:
                weighted += 1 / c['chance']
        scores[e['episode']] = round(min(1.0, (1 + weighted) / (10 + total)), 6)
    picks = sorted(scores, key=lambda x: (-scores[x], x))[:quota]
    return _u.save(TABLE, {
        'shelf': shelf,
        'surface': surface,
        'topic': topic,
        'quota': quota,
        'scores': scores,
        'picks': picks,
    })
