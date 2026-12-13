from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_recommend_outcome(self):
        self.before(8)
        result = run(self.path, 'recommend', {'shelf': 'r', 'surface': 'home', 'topic': '经济', 'quota': 2})
        for column, expected in {'picks': ['a', 'b']}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'lineups', 'r'))

    def test_lineups_filter(self):
        self.before(9)
        items = query(self.path, 'lineups', criteria={'shelf': 'r'})
        self.assertEqual(1, items['total'])
        self.assertEqual('r', items['items'][0]['shelf'])

    def test_recommend_idempotent_retry(self):
        self.before(8)
        body = {'shelf': 'r', 'surface': 'home', 'topic': '经济', 'quota': 2}
        result = run(self.path, 'recommend', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'recommend', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_recommend_stale_write(self):
        self.before(9)
        self.denied('recommend', {'shelf': 'r', 'surface': 'home', 'topic': '经济', 'quota': 2}, 'outdated', expected=0)

    def test_lineups_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'lineups', 'r')
        versions = query(self.path, 'lineups', 'r', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_shelf(self):
        self.before(8)
        body = {'shelf': 'r', 'surface': 'home', 'topic': '经济', 'quota': 2}
        del body['shelf']
        self.denied('recommend', body, 'missing')

    def test_unknown_shelf_after_8(self):
        self.before(8)
        self.denied('recommend', {'shelf': 'z', 'surface': 'offsite', 'topic': '经济', 'quota': 2}, 'unknown_shelf')

    def test_unmeasured_slots_after_6(self):
        self.before(6)
        self.denied('recommend', {'shelf': 'u', 'surface': 'home', 'topic': '经济', 'quota': 4}, 'unmeasured_slots')
