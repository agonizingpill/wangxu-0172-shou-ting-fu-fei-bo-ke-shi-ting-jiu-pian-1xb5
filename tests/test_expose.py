from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_expose_outcome(self):
        self.before(4)
        result = run(self.path, 'expose', {'card': 'c1', 'surface': 'home', 'episode': 'a', 'session': 's', 'position': 1})
        for column, expected in {'chance': 1.0}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'cards', 'c1'))

    def test_cards_filter(self):
        self.before(5)
        items = query(self.path, 'cards', criteria={'card': 'c1'})
        self.assertEqual(1, items['total'])
        self.assertEqual('c1', items['items'][0]['card'])

    def test_expose_idempotent_retry(self):
        self.before(4)
        body = {'card': 'c1', 'surface': 'home', 'episode': 'a', 'session': 's', 'position': 1}
        result = run(self.path, 'expose', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'expose', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_expose_stale_write(self):
        self.before(5)
        self.denied('expose', {'card': 'c1', 'surface': 'home', 'episode': 'a', 'session': 's', 'position': 1}, 'outdated', expected=0)

    def test_cards_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'cards', 'c1')
        versions = query(self.path, 'cards', 'c1', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_card(self):
        self.before(4)
        body = {'card': 'c1', 'surface': 'home', 'episode': 'a', 'session': 's', 'position': 1}
        del body['card']
        self.denied('expose', body, 'missing')

    def test_duplicate_slot_after_5(self):
        self.before(5)
        self.denied('expose', {'card': 'c3', 'surface': 'home', 'episode': 'b', 'session': 's', 'position': 1}, 'duplicate_slot')

    def test_unavailable_clip_after_13(self):
        self.before(13)
        self.denied('expose', {'card': 'x', 'surface': 'home', 'episode': 'b', 'session': 's2', 'position': 1}, 'unavailable_clip')
