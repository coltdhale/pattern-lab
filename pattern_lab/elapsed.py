"""Wall time is for dates. Measured durations use only a monotonic clock."""
import math


def scale(seconds):
    """Logarithmic resolution from 1/16 second to multi-day intervals."""
    return max(-4, min(20, math.floor(math.log2(max(seconds, 1/16)))))


class ElapsedSense:
    def __init__(self, db, clock):
        self.clock = clock
        self.db = db
        self.starts = {}
        db.execute("""CREATE TABLE IF NOT EXISTS elapsed_streams (
            stream TEXT PRIMARY KEY, seen REAL, seconds REAL, intervals INTEGER)""")

    def observe(self, stream, stamp):
        active, utc = stamp
        if not all(math.isfinite(v) and v >= 0 for v in stamp):
            raise ValueError('Invalid clock')
        row = self.db.execute('SELECT seen, seconds, intervals FROM elapsed_streams WHERE stream=?',
                              (stream,)).fetchone()
        last, mean, intervals = row or (active, 0, 0)
        if active < last:
            raise ValueError('Active clock moved backwards')
        gap = active - last if stream in self.starts and row else None
        start = self.starts.setdefault(stream, active)
        # Estimate the next gap from prior measurements only. A new episode
        # starts an interval, never counts process downtime as an observation.
        expected = mean if intervals else None
        signals = [f'time/hour/{int(utc // 3600) % 24}']
        if gap is not None:
            signals.insert(0, f'time/gap/{scale(gap)}')
            signals.append(f'time/elapsed/{scale(active-start)}')
            if expected:
                signals.append(f'time/relative/{scale(gap/expected)}')
            intervals += 1
            mean += (gap - mean) / min(intervals, 32)
        self.db.execute('INSERT OR REPLACE INTO elapsed_streams VALUES (?,?,?,?)',
                        (stream, active, mean, intervals))
        return dict(active=active, utc=utc, gap=gap, elapsed=active-start,
                    expected=expected, signals=signals, band=scale(gap) if gap is not None else None)
