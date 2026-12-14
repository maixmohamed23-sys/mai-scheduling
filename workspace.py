"""Private scenario persistence. All operations require a configured membership."""
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class Member:
    subject: str
    factory: str
    role: str


def member_for(subject, memberships):
    entry = memberships.get(subject)
    if entry and entry.get('factory') and entry.get('role') in ('planner', 'reviewer'):
        return Member(subject, entry['factory'], entry['role'])
    return None


class Workspace:
    def __init__(self, path, member):
        if not member or member.role not in ('planner', 'reviewer') or not member.factory:
            raise PermissionError('Factory membership required.')
        self.path = Path(path)
        self.member = member
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS drafts (
                factory TEXT NOT NULL, id TEXT NOT NULL, creator TEXT NOT NULL,
                name TEXT NOT NULL, payload TEXT NOT NULL, dataset BLOB NOT NULL,
                created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                reviewed TEXT, reviewer TEXT, PRIMARY KEY(factory,id))""")
            db.commit()

    def save(self, name, payload, dataset):
        key = uuid4().hex
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO drafts(factory,id,creator,name,payload,dataset) VALUES (?,?,?,?,?,?)',
                       (self.member.factory, key, self.member.subject, name, json.dumps(payload), dataset))
        return key

    def list(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT id,name,created,creator,reviewed FROM drafts WHERE factory=? ORDER BY created DESC',
                              (self.member.factory,)).fetchall()

    def load(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute('SELECT payload,dataset FROM drafts WHERE factory=? AND id=?',
                             (self.member.factory, key)).fetchone()
        if row is None:
            raise KeyError('Scenario unavailable.')
        return json.loads(row[0]), row[1]

    def approve(self, key):
        if self.member.role != 'reviewer':
            raise PermissionError('Reviewer membership required.')
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute('UPDATE drafts SET reviewed=CURRENT_TIMESTAMP,reviewer=? WHERE factory=? AND id=? AND reviewed IS NULL',
                                (self.member.subject, self.member.factory, key))
            return result.rowcount == 1
