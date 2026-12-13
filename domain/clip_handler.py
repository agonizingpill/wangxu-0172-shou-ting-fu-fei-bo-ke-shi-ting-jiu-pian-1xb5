"""试听切片。业务写入与关联状态变更共享一个事务。"""

from domain.episodes import EpisodesRecord as Model
from runtime.validation import require, shape, check

TABLE = 'episodes'
COMMAND = 'clip'
TITLE = '试听切片'
INPUTS = {
    'episode': 'str',
    'series': 'str',
    'topic': 'str',
    'seconds': 'int',
    'active': 'bool',
}
OUTPUTS = []


def apply(_u, body):
    shape(body, INPUTS)
    episode = check('episode', body['episode'], str)
    series = check('series', body['series'], str)
    topic = check('topic', body['topic'], str)
    seconds = check('seconds', body['seconds'], int)
    active = check('active', body['active'], bool)

    old = _u.one(TABLE, episode)
    require(10 <= seconds <= 600, 'clip_length')
    if old:
        require(old['series'] == series, 'series_locked')
        require(old['seconds'] != seconds or old['active'] != active or old['topic'] != topic, 'unchanged_clip')
    return _u.save(TABLE, {
        'episode': episode,
        'series': series,
        'topic': topic,
        'seconds': seconds,
        'active': active,
    })
