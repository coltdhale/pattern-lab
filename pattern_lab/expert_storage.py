"""Keep dormant models addressable by their uncompressed search headers."""
import json
import zlib


def unpack(value):
    if isinstance(value, bytes):
        value = zlib.decompress(value)
    return json.loads(value)


class Archive:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS expert_idle (
                expert INTEGER PRIMARY KEY, touched INTEGER);
            CREATE INDEX IF NOT EXISTS expert_age ON expert_idle(touched);
            CREATE TABLE IF NOT EXISTS expert_cold (
                expert INTEGER PRIMARY KEY, model BLOB);
            CREATE TABLE IF NOT EXISTS expert_work (
                expert INTEGER PRIMARY KEY, issued INTEGER DEFAULT 0, units INTEGER DEFAULT 0,
                recalls INTEGER DEFAULT 0, inputs INTEGER DEFAULT 0, used INTEGER DEFAULT 0);
        """)
        # Initialize the working set on older checkpoints, including specialists
        # discovered before the first real use of their forecast.
        db.execute("""INSERT OR IGNORE INTO expert_idle
            SELECT id,max(last,started) FROM expert_keys
            WHERE NOT EXISTS (SELECT 1 FROM expert_cold c WHERE c.expert=expert_keys.id)""")

    def touch(self, ident, decision):
        row = self.db.execute('DELETE FROM expert_cold WHERE expert=? RETURNING model',
                              (ident,)).fetchone()
        if row:
            self.db.execute('UPDATE expert_models SET body=? WHERE id=?',
                            (zlib.decompress(row[0]).decode(), ident))
            self.db.execute("""INSERT INTO expert_work(expert,recalls) VALUES(?,1)
                ON CONFLICT(expert) DO UPDATE SET recalls=recalls+1""", (ident,))
        self.db.execute("""INSERT INTO expert_idle VALUES (?,?)
            ON CONFLICT(expert) DO UPDATE SET touched=max(touched,excluded.touched)""",
                        (ident, decision))

    def charge(self, ident, units, inputs, used):
        self.db.execute("""INSERT INTO expert_work(expert,issued,units,inputs,used)
            VALUES(?,1,?,?,?) ON CONFLICT(expert) DO UPDATE SET
            issued=issued+1,units=units+excluded.units,inputs=inputs+excluded.inputs,
            used=used+excluded.used""", (ident, units, inputs, int(used)))

    def retire(self, decision, limit):
        # A real decision timestamp drives aging. Repeated quiet calls can
        # drain the queue but never count as additional elapsed experience.
        rows = self.db.execute("""SELECT i.expert,m.body FROM expert_idle i
            JOIN expert_models m ON m.id=i.expert WHERE i.touched<?
            ORDER BY i.touched,i.expert LIMIT ?""", (decision-1024, limit)).fetchall()
        for ident, body in rows:
            self.db.execute('DELETE FROM expert_idle WHERE expert=?', (ident,))
            self.db.execute('INSERT INTO expert_cold VALUES (?,?)',
                            (ident, zlib.compress(body.encode(), 1)))
            # Keep the count readable by a graph projection. Confidence and
            # stage payloads can stay compressed until read, even on recall.
            self.db.execute("""UPDATE expert_models SET body=json_object('count',
                json_extract(body,'$.count')) WHERE id=?""", (ident,))
            for table, column in (('expert_confidence', 'evidence'), ('expert_revisions', 'body')):
                entries = self.db.execute(f"""SELECT rowid,{column} FROM {table}
                    WHERE expert=? AND typeof({column})='text' AND length({column})>180""",
                    (ident,)).fetchall()
                for rowid, data in entries:
                    self.db.execute(f'UPDATE {table} SET {column}=? WHERE rowid=?',
                                    (zlib.compress(data.encode(), 1), rowid))

    def explain(self, ident):
        work = self.db.execute("""SELECT issued,units,recalls,inputs,used
            FROM expert_work WHERE expert=?""", (ident,)).fetchone()
        return dict(dormant=bool(self.db.execute('SELECT 1 FROM expert_cold WHERE expert=?',
                                                 (ident,)).fetchone()),
                    **dict(zip(('issued','work_units','recalls','inputs','compositions'),
                               work or (0,)*5)))
