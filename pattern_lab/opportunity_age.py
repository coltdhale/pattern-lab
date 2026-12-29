"""Track how long newly available controls remain observable at each location."""
import json


class OpportunityAge:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS opportunity_site (
                site TEXT PRIMARY KEY, menu TEXT, chosen TEXT, openings TEXT, stamp REAL, tick INTEGER);
            CREATE TABLE IF NOT EXISTS opportunity_windows (
                trigger TEXT, control TEXT, band INTEGER, trials INTEGER, ended INTEGER,
                PRIMARY KEY(trigger,control,band)) WITHOUT ROWID;
        """)
        self.current = None

    def reset(self):
        self.current = None
        self.db.execute('DELETE FROM opportunity_site')

    def observe(self, site, menu, stamp, tick):
        row = self.db.execute('SELECT menu,chosen,openings,stamp FROM opportunity_site WHERE site=?',
                              (site,)).fetchone()
        openings = {}
        if row and stamp >= row[3]:
            old, chosen, saved, then = row
            old, saved = set(json.loads(old)), json.loads(saved)
            # A visit elsewhere says nothing about a local disappearance.
            # Settle only at the next observation here, using the age known
            # when the control was actually tried.
            if chosen in saved:
                trigger, start = saved[chosen]
                band = int(max(0., then-start)).bit_length()
                self.db.execute("""INSERT INTO opportunity_windows VALUES(?,?,?,1,?)
                    ON CONFLICT(trigger,control,band) DO UPDATE SET
                    trials=trials+1, ended=ended+excluded.ended""",
                    (trigger, chosen, band, int(chosen not in menu)))
            openings = {a: pair for a,pair in saved.items() if a in menu}
            for control in set(menu)-old:
                openings[control] = (chosen, then)
        self.current = (site, json.dumps(menu), json.dumps(openings), stamp, tick)
        self.ages = {}
        exposure = {}
        for control, (trigger, start) in openings.items():
            seconds = max(0., stamp-start)
            band = int(seconds).bit_length()
            self.ages[control] = seconds
            # Share evidence across places only for the same observed
            # transition. An unexplored delay gets the original curiosity.
            counts = self.db.execute("""SELECT trials,ended FROM opportunity_windows
                WHERE trigger=? AND control=? AND band=?""", (trigger, control, band)).fetchone()
            if counts:
                trials, ended = counts
                exposure[control] = ended * ended / trials
        return exposure

    def record(self, action):
        site, menu, openings, stamp, tick = self.current
        self.db.execute('INSERT OR REPLACE INTO opportunity_site VALUES(?,?,?,?,?,?)',
                        (site, menu, action, openings, stamp, tick))
        self.db.execute('DELETE FROM opportunity_site WHERE tick<?', (tick-1024,))
        self.current = None
