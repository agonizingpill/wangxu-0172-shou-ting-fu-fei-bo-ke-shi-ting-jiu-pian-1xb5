"""检视率标定的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class PositionsRecord:
    surface: str
    first: int
    examined: list
    propensities: dict
    rev: int

    identity = 'surface'
    schema = """
CREATE TABLE IF NOT EXISTS "positions" (
    "surface" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("surface")) > 0),
    "first" INTEGER NOT NULL,
    "examined" TEXT NOT NULL CHECK(json_valid("examined") AND json_type("examined") = 'array'),
    "propensities" TEXT NOT NULL CHECK(json_valid("propensities") AND json_type("propensities") = 'object'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.surface = check('surface', self.surface, str)
        self.first = check('first', self.first, int)
        self.examined = check('examined', self.examined, list)
        self.propensities = check('propensities', self.propensities, dict)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.surface, 'different_record')
            require(previous['rev'] + 1 == self.rev, 'revision_gap')
        else:
            require(self.rev == 1, 'no_predecessor')
        before = previous or {}
        changes = {}
        for field, value in self.as_record().items():
            if field in ('rev', self.identity):
                continue
            if field not in before or before[field] != value:
                changes[field] = {'from': before.get(field), 'to': value}
        return changes

    def write(self, db):
        parameters = (
            self.surface,
            self.first,
            encode(self.examined),
            encode(self.propensities),
            self.rev,
        )
        db.execute('''
            INSERT INTO "positions" ("surface", "first", "examined", "propensities", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("surface") DO UPDATE SET
                "first" = excluded."first",
                "examined" = excluded."examined",
                "propensities" = excluded."propensities",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            surface=row['surface'],
            first=row['first'],
            examined=decode(row['examined']),
            propensities=decode(row['propensities']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "positions" WHERE "surface" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "positions" ORDER BY "surface"')
        return [cls.unpack(item) for item in cursor]

    @classmethod
    def select(cls, db, criteria, limit, offset):
        kinds = {column.name: column.type for column in fields(cls)}
        clauses = []
        parameters = []
        require(type(criteria) is dict, 'invalid_filter')
        for name, raw in criteria.items():
            require(name in kinds, 'unknown_filter', name)
            kind = kinds[name]
            value = check(name, raw, kind)
            if kind in (dict, list):
                value = encode(value)
            clauses.append(f'"{name}" = ?')
            parameters.append(value)
        condition = ' AND '.join(clauses) or '1'
        source = ' FROM "positions" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "surface" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
