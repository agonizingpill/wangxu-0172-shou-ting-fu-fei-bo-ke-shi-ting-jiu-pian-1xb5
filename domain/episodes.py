"""试听切片的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class EpisodesRecord:
    episode: str
    series: str
    topic: str
    seconds: int
    active: bool
    rev: int

    identity = 'episode'
    schema = """
CREATE TABLE IF NOT EXISTS "episodes" (
    "episode" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("episode")) > 0),
    "series" TEXT NOT NULL CHECK(length(trim("series")) > 0),
    "topic" TEXT NOT NULL CHECK(length(trim("topic")) > 0),
    "seconds" INTEGER NOT NULL,
    "active" INTEGER NOT NULL CHECK("active" IN (0, 1)),
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "episodes_series" ON "episodes"("series", "episode");
CREATE INDEX IF NOT EXISTS "episodes_topic" ON "episodes"("topic", "episode");
"""

    def __post_init__(self):
        self.episode = check('episode', self.episode, str)
        self.series = check('series', self.series, str)
        self.topic = check('topic', self.topic, str)
        self.seconds = check('seconds', self.seconds, int)
        self.active = check('active', self.active, bool)
        self.rev = check('rev', self.rev, int)
        require(self.rev > 0, 'invalid_revision')

    def as_record(self):
        return asdict(self)

    def difference(self, previous):
        if previous is not None:
            require(previous[self.identity] == self.episode, 'different_record')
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
            self.episode,
            self.series,
            self.topic,
            self.seconds,
            self.active,
            self.rev,
        )
        db.execute('''
            INSERT INTO "episodes" ("episode", "series", "topic", "seconds", "active", "rev")
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT("episode") DO UPDATE SET
                "series" = excluded."series",
                "topic" = excluded."topic",
                "seconds" = excluded."seconds",
                "active" = excluded."active",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            episode=row['episode'],
            series=row['series'],
            topic=row['topic'],
            seconds=row['seconds'],
            active=bool(row['active']),
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "episodes" WHERE "episode" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "episodes" ORDER BY "episode"')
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
        source = ' FROM "episodes" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "episode" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
