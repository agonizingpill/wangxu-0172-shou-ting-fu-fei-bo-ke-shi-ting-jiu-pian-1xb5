"""检视率标定。业务写入与关联状态变更共享一个事务。"""
import re
from domain.positions import PositionsRecord as Model
from runtime.validation import require, shape, check

TABLE = 'positions'
COMMAND = 'calibrate'
TITLE = '检视率标定'
INPUTS = {
    'surface': 'str',
    'first': 'int',
    'examined': 'list',
}
OUTPUTS = ['propensities']


def apply(_u, body):
    shape(body, INPUTS)
    surface = check('surface', body['surface'], str)
    first = check('first', body['first'], int)
    examined = check('examined', body['examined'], list)


    require(first >= 10 and 1 <= len(examined) <= 30, 'insufficient_probes')
    previous = first
    propensities = {'1': 1.0}
    for i, number in enumerate(examined, 2):
        require(re.fullmatch('[0-9]{1,9}', number), 'invalid_count')
        count = int(number)
        require(0 < count <= previous, 'not_monotone')
        propensities[str(i)] = max(0.1, round(count / first, 6))
        previous = count
    return _u.save(TABLE, {
        'surface': surface,
        'first': first,
        'examined': examined,
        'propensities': propensities,
    })
