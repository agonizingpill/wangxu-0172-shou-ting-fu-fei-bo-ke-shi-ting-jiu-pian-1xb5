"""有效起播。业务写入与关联状态变更共享一个事务。"""

from domain.listens import ListensRecord as Model
from runtime.validation import require, shape, check

TABLE = 'listens'
COMMAND = 'listen'
TITLE = '有效起播'
INPUTS = {
    'card': 'str',
    'played': 'int',
    'audible': 'bool',
}
OUTPUTS = ['engaged']


def apply(_u, body):
    shape(body, INPUTS)
    card = check('card', body['card'], str)
    played = check('played', body['played'], int)
    audible = check('audible', body['audible'], bool)
    one = _u.one
    old = _u.one(TABLE, card)
    c = one('cards', card)
    require(c, 'unknown_card')
    e = one('episodes', c['episode'])
    require(e['active'] and e['rev'] == c['clip_rev'], 'replaced_clip')
    require(0 <= played <= e['seconds'], 'bad_duration')
    require(not old or (not old['engaged'] and played > old['played']), 'replayed')
    engaged = audible and played >= 5
    return _u.save(TABLE, {
        'card': card,
        'played': played,
        'audible': audible,
        'engaged': engaged,
    })
