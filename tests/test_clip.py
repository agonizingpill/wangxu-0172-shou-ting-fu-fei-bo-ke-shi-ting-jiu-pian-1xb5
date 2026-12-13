from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_clip_outcome(self):
        self.before(0)
        result = run(self.path, 'clip', {'episode': 'a', 'series': '西岸', 'topic': '经济', 'seconds': 40, 'active': True})
        for column, expected in {'active': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'episodes', 'a'))

    def test_episodes_filter(self):
        self.before(1)
        items = query(self.path, 'episodes', criteria={'episode': 'a'})
        self.assertEqual(1, items['total'])
        self.assertEqual('a', items['items'][0]['episode'])

    def test_clip_idempotent_retry(self):
        self.before(0)
        body = {'episode': 'a', 'series': '西岸', 'topic': '经济', 'seconds': 40, 'active': True}
        result = run(self.path, 'clip', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'clip', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_clip_stale_write(self):
        self.before(1)
        self.denied('clip', {'episode': 'a', 'series': '西岸', 'topic': '经济', 'seconds': 40, 'active': True}, 'outdated', expected=0)

    def test_episodes_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'episodes', 'a')
        versions = query(self.path, 'episodes', 'a', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_episode(self):
        self.before(0)
        body = {'episode': 'a', 'series': '西岸', 'topic': '经济', 'seconds': 40, 'active': True}
        del body['episode']
        self.denied('clip', body, 'missing')

    def test_series_locked_after_1(self):
        self.before(1)
        self.denied('clip', {'episode': 'a', 'series': '北湾', 'topic': '经济', 'seconds': 40, 'active': True}, 'series_locked')
