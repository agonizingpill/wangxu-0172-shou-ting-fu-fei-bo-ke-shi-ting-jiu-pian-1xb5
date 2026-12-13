"""投放快照的记录、数据约束与检索。"""
from dataclasses import dataclass, asdict, fields
from runtime.validation import check, require
from runtime.codec import decode, encode


@dataclass(slots=True)
class CardsRecord:
    card: str
    surface: str
    episode: str
    session: str
    position: int
    chance: float
    clip_rev: int
    curve_rev: int
    rev: int

    identity = 'card'
    schema = """
CREATE TABLE IF NOT EXISTS "cards" (
    "card" TEXT NOT NULL PRIMARY KEY CHECK(length(trim("card")) > 0),
    "surface" TEXT NOT NULL CHECK(length(trim("surface")) > 0),
    "episode" TEXT NOT NULL CHECK(length(trim("episode")) > 0),
    "session" TEXT NOT NULL CHECK(length(trim("session")) > 0),
    "position" INTEGER NOT NULL,
    "chance" REAL NOT NULL,
    "clip_rev" INTEGER NOT NULL,
    "curve_rev" INTEGER NOT NULL,
    "rev" INTEGER NOT NULL CHECK(rev > 0)
);
CREATE INDEX IF NOT EXISTS "cards_surface" ON "cards"("surface", "card");
CREATE INDEX IF NOT EXISTS "cards_episode" ON "cards"("episode", "card");
CREATE INDEX IF NOT EXISTS "cards_session" ON "cards"("session", "card");
"""

    def __post_init__(self):
        self.card = check('card', self.card, str)
        self.surface = check('surface', self.surface, str)
        self.episode = check('episode', self.episode, str)
        self.session = check('session', self.session, str)
        self.position = check('position', self.position, int)
        self.chance = check('chance', self.chance, float)
        self.clip_rev = check('clip_rev', self.clip_rev, int)
        self.curve_rev = check('curve_rev', self.curve_rev, int)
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
            self.surface,
            self.episode,
            self.session,
            self.position,
            self.chance,
            self.clip_rev,
            self.curve_rev,
            self.rev,
        )
        db.execute('''
            INSERT INTO "cards" ("card", "surface", "episode", "session", "position", "chance", "clip_rev", "curve_rev", "rev")
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT("card") DO UPDATE SET
                "surface" = excluded."surface",
                "episode" = excluded."episode",
                "session" = excluded."session",
                "position" = excluded."position",
                "chance" = excluded."chance",
                "clip_rev" = excluded."clip_rev",
                "curve_rev" = excluded."curve_rev",
                "rev" = excluded."rev"
        ''', parameters)

    @classmethod
    def unpack(cls, row):
        return cls(
            card=row['card'],
            surface=row['surface'],
            episode=row['episode'],
            session=row['session'],
            position=row['position'],
            chance=row['chance'],
            clip_rev=row['clip_rev'],
            curve_rev=row['curve_rev'],
            rev=row['rev'],
        ).as_record()

    @classmethod
    def find(cls, db, ref):
        row = db.execute(
            'SELECT * FROM "cards" WHERE "card" = ?', (ref,)
        ).fetchone()
        if row is None:
            return None
        return cls.unpack(row)

    @classmethod
    def scan(cls, db):
        cursor = db.execute('SELECT * FROM "cards" ORDER BY "card"')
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
        source = ' FROM "cards" WHERE ' + condition
        count = db.execute('SELECT COUNT(*)' + source, parameters).fetchone()[0]
        cursor = db.execute(
            'SELECT *' + source + ' ORDER BY "card" LIMIT ? OFFSET ?',
            parameters + [limit, offset],
        )
        items = [cls.unpack(row) for row in cursor]
        end = offset + len(items)
        return {'total': count, 'items': items, 'next': end if end < count else None}
