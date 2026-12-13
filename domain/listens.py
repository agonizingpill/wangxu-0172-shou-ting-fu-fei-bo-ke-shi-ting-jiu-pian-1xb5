"""有效起播的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class ListensRecord:
    card: str
    played: int
    audible: bool
    engaged: bool
    rev: int

    identity = 'card'
    schema = """
CREATE TABLE IF NOT EXISTS "listens" (
    "card" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("card")) > 0),
    "played" INTEGER NOT NULL,
    "audible" INTEGER NOT NULL CHECK("audible" IN (0, 1)),
    "engaged" INTEGER NOT NULL CHECK("engaged" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);

"""

    def __post_init__(self):
        self.card = check('card', self.card, str)
        self.played = check('played', self.played, int)
        self.audible = check('audible', self.audible, bool)
        self.engaged = check('engaged', self.engaged, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.card, 'different_record')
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
            self.card,
            self.played,
            self.audible,
            self.engaged,
            self.rev,
        )
        db.execute('''
            INSERT INTO "listens" ("card", "played", "audible", "engaged", "rev")
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT("card") DO UPDATE SET
                "played" = excluded."played",
                "audible" = excluded."audible",
                "engaged" = excluded."engaged",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            card=row['card'],
            played=row['played'],
            audible=bool(row['audible']),
            engaged=bool(row['engaged']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "listens" WHERE "card" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "listens" ORDER BY "card"')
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
        source = ' FROM "listens" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "card" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
