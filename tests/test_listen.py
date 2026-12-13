from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_listen_outcome(self):
        self.before(6)
        result = run(self.path, 'listen', {'card': 'c1', 'played': 8, 'audible': True})
        for column, expected in {'engaged': True}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'listens', 'c1'))

    def test_listens_filter(self):
        self.before(7)
        items = query(self.path, 'listens', criteria={'card': 'c1'})
        self.assertEqual(1, items['total'])
        self.assertEqual('c1', items['items'][0]['card'])

    def test_listen_idempotent_retry(self):
        self.before(6)
        body = {'card': 'c1', 'played': 8, 'audible': True}
        result = run(self.path, 'listen', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'listen', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_listen_stale_write(self):
        self.before(7)
        self.denied('listen', {'card': 'c1', 'played': 8, 'audible': True}, 'outdated', expected=0)

    def test_listens_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'listens', 'c1')
        versions = query(self.path, 'listens', 'c1', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_card(self):
        self.before(6)
        body = {'card': 'c1', 'played': 8, 'audible': True}
        del body['card']
        self.denied('listen', body, 'missing')

    def test_bad_duration_after_6(self):
        self.before(6)
        self.denied('listen', {'card': 'c1', 'played': 41, 'audible': True}, 'bad_duration')

    def test_replaced_clip_after_13(self):
        self.before(13)
        self.denied('listen', {'card': 'c2', 'played': 10, 'audible': True}, 'replaced_clip')

    def test_replayed_after_10(self):
        self.before(10)
        self.denied('listen', {'card': 'c2', 'played': 7, 'audible': True}, 'replayed')
