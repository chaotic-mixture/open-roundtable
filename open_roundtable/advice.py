"""Local snapshots of advisory ballots. A snapshot carries no votes or credits."""


def _motion(db, topic, version):
    latest = db.execute('''SELECT p.version,p.body,t.state FROM proposals p JOIN topics t ON p.topic=t.id
                           WHERE p.topic=? ORDER BY p.version DESC LIMIT 1''', (topic,)).fetchone()
    if type(version) is not int or version < 1 or not latest or latest[0] != version:
        raise ValueError('a current explicit proposal version is required at each table')
    return latest[1], latest[2]


def _counts(db, topic, archived=None):
    seats = db.execute('SELECT count(*) FROM members WHERE topic=?', (topic,)).fetchone()[0]
    if archived is None:
        ballots = db.execute('''SELECT v.agree,m.id FROM votes v
                                LEFT JOIN members m ON m.topic=v.topic AND m.id=v.member
                                WHERE v.topic=?''', (topic,))
    else:
        ballots = db.execute('''SELECT v.agree,m.id FROM prior_votes v
                                LEFT JOIN members m ON m.topic=v.topic AND m.id=v.member
                                WHERE v.topic=? AND v.version=?''', (topic, archived))
    yes = no = 0
    for agree, member in ballots:
        if member is None or agree not in (0, 1):
            raise ValueError('invalid advisory ballot')
        yes += agree
        no += 1 - agree
    if yes + no > seats or yes > seats // 2 + 1 or (archived is not None and yes * 2 > seats):
        raise ValueError('invalid advisory ballot')
    return yes, no, seats - yes - no


def _note(target, target_version, source, source_version, yes, no, uncast, current):
    return dict(target=target, target_version=target_version, source=source, source_version=source_version,
                yes=yes, no=no, uncast=uncast, approved=2 * yes > yes + no + uncast,
                matches_current_ballot=current)


def record_advice(db, target, source, target_version, source_version):
    """Called inside Kernel.observe's write transaction."""
    if target == source:
        raise ValueError('advice requires two separate topics')
    motion, state = _motion(db, target, target_version)
    origin, source_state = _motion(db, source, source_version)
    if origin != motion:
        raise ValueError('advice requires identical proposal text')
    yes, no, uncast = _counts(db, source)
    if (yes + no == 0 or source_state not in ('ACTIVE', 'PAUSED', 'RESOLVED')
            or (yes > no + uncast) != (source_state == 'RESOLVED')):
        raise ValueError('expected a recorded source ballot with a consistent majority')
    fields = (target, target_version, source, source_version, yes, no, uncast)
    if not db.execute('''SELECT 1 FROM ballot_advice WHERE target=? AND target_version=? AND
                         source=? AND source_version=? AND yes=? AND no=? AND uncast=?''', fields).fetchone():
        if state not in ('ACTIVE', 'PAUSED'):
            raise ValueError('a closed topic cannot receive new advice')
        db.execute('''INSERT INTO ballot_advice(target,target_version,source,source_version,yes,no,uncast)
                      VALUES (?,?,?,?,?,?,?)''', fields)
    return _note(*fields, True)


def read_advice(db, target):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ballot_advice'").fetchone():
        return []
    notes = []
    counts = {}
    prior = {}
    for version, source, observed, yes, no, uncast, same, latest in db.execute('''
            SELECT a.target_version,a.source,a.source_version,a.yes,a.no,a.uncast,t.body=s.body,
                   (SELECT max(version) FROM proposals WHERE topic=a.source)
            FROM ballot_advice a
            LEFT JOIN proposals t ON t.topic=a.target AND t.version=a.target_version
            LEFT JOIN proposals s ON s.topic=a.source AND s.version=a.source_version
            WHERE a.target=? ORDER BY a.id''', (target,)):
        key = (source, observed)
        if key not in counts:
            counts[key] = _counts(db, source, observed if observed != latest else None)
        recorded = counts[key]
        last_yes, last_no = prior.get(key, (0, 0))
        if (not same or source == target or any(type(n) is not int for n in (yes, no, uncast))
                or not last_yes <= yes <= recorded[0] or not last_no <= no <= recorded[1]
                or yes + no == 0 or yes + no + uncast != sum(recorded)
                or (yes > no + uncast and (yes, no, uncast) != recorded)):
            raise ValueError('invalid advisory snapshot')
        prior[key] = (yes, no)
        matches = observed == latest and (yes, no, uncast) == recorded
        notes.append(_note(target, version, source, observed, yes, no, uncast, matches))
    return notes
