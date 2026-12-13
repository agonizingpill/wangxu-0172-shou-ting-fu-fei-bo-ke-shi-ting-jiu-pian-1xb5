"""试听重排的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class LineupsRecord:
    shelf: str
    surface: str
    topic: str
    quota: int
    scores: dict
    picks: list
    rev: int

    identity = 'shelf'
    schema = """
CREATE TABLE IF NOT EXISTS "lineups" (
    "shelf" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("shelf")) > 0),
    "surface" TEXT NOT NULL CHECK(length(trim("surface")) > 0),
    "topic" TEXT NOT NULL CHECK(length(trim("topic")) > 0),
    "quota" INTEGER NOT NULL,
    "scores" TEXT NOT NULL CHECK(json_valid("scores") AND json_type("scores") = 'object'),
    "picks" TEXT NOT NULL CHECK(json_valid("picks") AND json_type("picks") = 'array'),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "lineups_surface" ON "lineups"("surface", "shelf");
CREATE INDEX IF NOT EXISTS "lineups_topic" ON "lineups"("topic", "shelf");
"""

    def __post_init__(self):
        self.shelf = check('shelf', self.shelf, str)
        self.surface = check('surface', self.surface, str)
        self.topic = check('topic', self.topic, str)
        self.quota = check('quota', self.quota, int)
        self.scores = check('scores', self.scores, dict)
        self.picks = check('picks', self.picks, list)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.shelf, 'different_record')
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
            self.shelf,
            self.surface,
            self.topic,
            self.quota,
            encode(self.scores),
            encode(self.picks),
            self.rev,
        )
        db.execute('''
            INSERT INTO "lineups" ("shelf", "surface", "topic", "quota", "scores", "picks", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("shelf") DO UPDATE SET
                "surface" = excluded."surface",
                "topic" = excluded."topic",
                "quota" = excluded."quota",
                "scores" = excluded."scores",
                "picks" = excluded."picks",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            shelf=row['shelf'],
            surface=row['surface'],
            topic=row['topic'],
            quota=row['quota'],
            scores=decode(row['scores']),
            picks=decode(row['picks']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "lineups" WHERE "shelf" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "lineups" ORDER BY "shelf"')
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
        source = ' FROM "lineups" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "shelf" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
