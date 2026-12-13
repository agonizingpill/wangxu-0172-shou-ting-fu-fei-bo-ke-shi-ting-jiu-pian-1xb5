"""投放快照。业务写入与关联状态变更共享一个事务。"""

from domain.cards import CardsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'cards'
COMMAND = 'expose'
TITLE = '投放快照'
INPUTS = {
    'card': 'str',
    'surface': 'str',
    'episode': 'str',
    'session': 'str',
    'position': 'int',
}
OUTPUTS = ['chance', 'clip_rev', 'curve_rev']


def apply(_u, body):
    shape(body, INPUTS)
    card = check('card', body['card'], str)
    surface = check('surface', body['surface'], str)
    episode = check('episode', body['episode'], str)
    session = check('session', body['session'], str)
    position = check('position', body['position'], int)
    one = _u.one
    rows = _u.rows
    old = _u.one(TABLE, card)
    p = one('positions', surface)
    e = one('episodes', episode)
    require(p and str(position) in p['propensities'], 'missing_position')
    require(e and e['active'], 'unavailable_clip')
    require(not old, 'card_reused')
    for c in rows('cards'):
        if c['surface'] == surface and c['session'] == session:
            require(c['episode'] != episode and c['position'] != position, 'duplicate_slot')
    chance = p['propensities'][str(position)]
    clip_rev, curve_rev = (e['rev'], p['rev'])
    return _u.save(TABLE, {
        'card': card,
        'surface': surface,
        'episode': episode,
        'session': session,
        'position': position,
        'chance': chance,
        'clip_rev': clip_rev,
        'curve_rev': curve_rev,
    })
