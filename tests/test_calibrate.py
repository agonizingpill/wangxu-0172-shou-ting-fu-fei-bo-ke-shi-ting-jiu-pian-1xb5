from tests import StoreCase
from runtime.commands import run, query


class BusinessCases(StoreCase):
    def test_calibrate_outcome(self):
        self.before(2)
        result = run(self.path, 'calibrate', {'surface': 'home', 'first': 100, 'examined': ['50', '25']})
        for column, expected in {'propensities': {'1': 1.0, '2': 0.5, '3': 0.25}}.items():
            self.assertEqual(expected, result[column])
        self.assertEqual(result, query(self.path, 'positions', 'home'))

    def test_positions_filter(self):
        self.before(3)
        items = query(self.path, 'positions', criteria={'surface': 'home'})
        self.assertEqual(1, items['total'])
        self.assertEqual('home', items['items'][0]['surface'])

    def test_calibrate_idempotent_retry(self):
        self.before(2)
        body = {'surface': 'home', 'first': 100, 'examined': ['50', '25']}
        result = run(self.path, 'calibrate', body, token='retry')
        snapshot = self.state()
        self.assertEqual(result, run(self.path, 'calibrate', body, token='retry'))
        self.assertEqual(snapshot, self.state())

    def test_calibrate_stale_write(self):
        self.before(3)
        self.denied('calibrate', {'surface': 'home', 'first': 100, 'examined': ['50', '25']}, 'outdated', expected=0)

    def test_positions_history(self):
        self.before(len(self.flow))
        latest = query(self.path, 'positions', 'home')
        versions = query(self.path, 'positions', 'home', history=True)
        self.assertEqual(latest, versions[-1]['snapshot'])
        self.assertEqual(list(range(1, latest['rev']+1)), [v['rev'] for v in versions])

    def test_missing_surface(self):
        self.before(2)
        body = {'surface': 'home', 'first': 100, 'examined': ['50', '25']}
        del body['surface']
        self.denied('calibrate', body, 'missing')

    def test_not_monotone_after_3(self):
        self.before(3)
        self.denied('calibrate', {'surface': 'home', 'first': 80, 'examined': ['90']}, 'not_monotone')

    def test_not_monotone_after_3_case_1(self):
        self.before(3)
        self.denied('calibrate', {'surface': 'home', 'first': 100, 'examined': ['40', '80']}, 'not_monotone')
