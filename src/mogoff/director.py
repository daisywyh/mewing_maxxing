"""director plug-in: the endless fight loop.

Every round two catalogue items fight for FIGHT seconds while their heads
circle each other, lunge and trade hits. The winner is picked at random,
stays on (keeping its corner, A or B) and meets a new random challenger;
the loser leaves the crowd for good. Between rounds there is a short
countdown. When no challengers are left the champion implodes alone and the
roster resets.

Round phases (phase_id / phase):
  0 title      VS card / MOG OFF title, heads squared up in their corners
  1 fight      FIGHT seconds of circling, lunges and hits
  2 ko         the loser is knocked out of the ring, the winner celebrates
  3 countdown  COUNTDOWN seconds counting down to the next round
  4 implode    the last champion implodes alone, then the roster resets

Outputs (all inside custom_content/mogoff/director, see docs/ARCHITECTURE.md):
  fighters   CHOP  a_tx a_ty a_tz a_ry b_tx b_ty b_tz b_ry shake (contract)
  state      CHOP  fight state for the HUD, faces and crowd (FIGHT_STATE)
  state_table DAT  the same as name/value text rows, plus item names
  roster     DAT   one row per catalogue item: id name file status wins
"""
import math
import random

import td

from . import config as C
from .util import create, setp

FIGHTER_CHANS = ('a_tx', 'a_ty', 'a_tz', 'a_ry', 'b_tx', 'b_ty', 'b_tz', 'b_ry', 'shake',
                 # gesture offsets in degrees (film choreography): turn, nod, tilt
                 'a_gry', 'a_grx', 'a_grz', 'b_gry', 'b_grx', 'b_grz')
FIGHT_STATE = (
    'phase_id',     # 0 title, 1 fight, 2 ko, 3 countdown, 4 implode, 5 end (film only)
    'phase_time',   # seconds since the phase started
    'phase_left',   # seconds left in the phase
    'round',        # 1, 2, 3 ... (resets with the roster)
    'round_time',   # seconds into the fight (0..fight length, holds after)
    'round_left',   # seconds left in the fight (fight length..0)
    'countdown',    # whole seconds left in the countdown phase (N..1), 0 otherwise
    'winner',       # -1 undecided, 0 A won, 1 B won (set at the end of the fight)
    'a_item', 'b_item',  # roster ids of the items in corners A and B (-1 none)
    'a_wins', 'b_wins',  # consecutive wins of each corner's item (grotesqueness)
    'a_psl', 'b_psl',    # PSL score 0..8 (shown as a number beside the bar)
    'a_hp', 'b_hp',      # health bar 0..1: full at the bell, each hit takes a chunk
    'a_mog', 'b_mog',    # mog / morph amount 0..1 (item -> mewing face)
    'a_vis', 'b_vis',    # 0..1 presence (challenger enters, loser vanishes)
    'a_hit', 'b_hit',    # 0..1 pulse when that corner lands a hit
    'remaining',    # items still in the roster (fighting + crowd)
)
PHASES = ('title', 'fight', 'ko', 'countdown', 'implode', 'end')

# Default timings in seconds (live-editable on the director's Fight page).
FIGHT = 60.0
TITLE = 3.0
KO = 4.0
COUNTDOWN = 5.0
IMPLODE = 6.0
DEFAULT_ROSTER = 24
HEAD_LIMIT = 1.8   # keeps the fighters off the screen seams at the cube corners
# The fight line sits off the cube's camera axes so that from behind either
# head the other one is still in view; circling sways around it.
FIGHT_AXIS = math.radians(45.0)
FIGHT_SWAY = math.radians(10.0)
ORBIT_SPEED = 0.7   # circling rate (rad/s at full heat): a full lap every ~10 s
HIT_DAMAGE = (0.08, 0.12)   # health-bar chunk per hit
CORNER_SCALE = 1.9   # corner distance (x ORBIT_RADIUS): start far back so the clash reads
FIGHT_SCALE = 1.2    # fight orbit (x ORBIT_RADIUS)
CHARGE_LEN = 0.6     # seconds both heads charge out of their corners at FIGHT!
HITSTOP = 0.1      # seconds the fight freezes on impact (~6 frames)
STANCE_HZ = 0.95   # Tekken-style idle bounce: weight shifts side to side

# Film mode (root parameter Film): one finite tournament, and every fight is a
# duet of PHRASE_BEATS-beat phrases instead of free circling.
#   mirror  both heads do the same gesture at once, as each other's mirror image
#   canon   the follower repeats the leader's gestures CANON_DELAY beats later
#   unison  both turn to the camera side and move as one chorus line
#   clash   the original lunges and hits, on the beat
# The other phrases end on one accent hit by their leader.
BEAT = 0.6
PHRASE_BEATS = 8
CANON_DELAY = 2
FILM_PHRASES = ('mirror', 'canon', 'unison', 'clash')
FILM_ROSTER = 6
END = 4.0           # seconds of empty ring after the implosion (fade out)
SLOWMO = 0.25       # time scale right after the last hit of a round
SLOWMO_LEN = 0.6    # real seconds the slow motion lasts
# Gestures: peak (rise m, side m, forward m, turn deg, nod deg, tilt deg).
GESTURES = {
    'hold': (0.0, 0.0, 0.0, 0.0, 0.0, 0.0),
    'tilt_l': (0.0, 0.0, 0.0, 0.0, 0.0, 20.0),      # canthal tilt
    'tilt_r': (0.0, 0.0, 0.0, 0.0, 0.0, -20.0),
    'jut': (0.0, 0.0, 0.3, 0.0, -12.0, 0.0),        # jaw thrust
    'rise': (0.4, 0.0, 0.0, 0.0, -6.0, 0.0),        # heightmog
    'bow': (0.0, 0.0, 0.1, 0.0, 16.0, 0.0),
    'profile_l': (0.0, 0.0, 0.0, 70.0, 0.0, 0.0),   # show the side profile
    'profile_r': (0.0, 0.0, 0.0, -70.0, 0.0, 0.0),
    'sway_l': (0.0, 0.35, 0.0, 0.0, 0.0, 8.0),
    'sway_r': (0.0, -0.35, 0.0, 0.0, 0.0, -8.0),
}
GESTURE_NAMES = tuple(n for n in GESTURES if n != 'hold')

EXEC_TEXT = '''import mogoff.director
def onFrameStart(frame):
\tmogoff.director.update(me.parent())
'''

PAREXEC_TEXT = '''import mogoff.director
def onPulse(par):
\tif par.name == 'Skip':
\t\tmogoff.director.skip(par.owner)
\telif par.name == 'Restart':
\t\tmogoff.director.restart(par.owner)
'''

_states = {}


# ----------------------------------------------------------------- build

def _constant(comp, name, chans, x, y):
    chop = create(comp, 'constantCHOP', name, x, y)
    try:
        chop.seq.const.numBlocks = len(chans)
    except Exception:  # noqa: BLE001  older builds have fixed const0..N slots
        pass
    for i, n in enumerate(chans):
        setp(chop, **{'const{}name'.format(i): n})
    return chop


def _custom_pars(comp):
    page = comp.appendCustomPage('Fight')
    for name, label, default, hi in (('Fightsecs', 'Fight Seconds', FIGHT, 120),
                                     ('Titlesecs', 'Title Seconds', TITLE, 10),
                                     ('Kosecs', 'KO Seconds', KO, 10),
                                     ('Countdownsecs', 'Countdown Seconds', COUNTDOWN, 10),
                                     ('Timescale', 'Time Scale', 1.0, 10)):
        p = page.appendFloat(name, label=label)[0]
        p.default, p.normMin, p.normMax, p.min, p.clampMin = default, 0, hi, 0, True
        p.val = default
    p = page.appendInt('Rostersize', label='Roster Size')[0]
    p.default, p.normMin, p.normMax, p.min, p.clampMin = _roster_size(), 2, _roster_size(), 2, True
    p.max, p.clampMax = _roster_size(), True
    p.val = p.default
    page.appendPulse('Skip', label='Skip To Next Phase')
    page.appendPulse('Restart', label='Restart Tournament')


ROSTER_CSVS = ('assets/museum/index.csv', 'assets/catalogue/index.csv')
_catalogue = None


def catalogue():
    """Roster items as dicts (id, name, file, ...) from the first of ROSTER_CSVS
    that has rows, in csv order. Falls back to config.CATALOGUE_ITEMS or generic names."""
    global _catalogue
    if _catalogue is None:
        items = []
        try:
            import csv
            import io
            from .util import read_text
            for path in ROSTER_CSVS:
                try:
                    items = [dict(r) for r in csv.DictReader(io.StringIO(read_text(path)))]
                except Exception:  # noqa: BLE001
                    items = []
                if items:
                    break
        except Exception:  # noqa: BLE001
            items = []
        if not items:
            names = getattr(C, 'CATALOGUE_ITEMS', None) or [
                'ITEM {:02d}'.format(i + 1) for i in range(DEFAULT_ROSTER)]
            items = [{'id': str(n), 'name': str(n), 'file': ''} for n in names]
        _catalogue = items
    return _catalogue


def _roster_size():
    return len(catalogue())


def _item_name(i):
    items = catalogue()
    return (items[i].get('name') or items[i]['id']) if 0 <= i < len(items) else ''


def _item_short(i):
    items = catalogue()
    return (items[i].get('short') or _item_name(i)) if 0 <= i < len(items) else ''


def _item_subtitle(i):
    items = catalogue()
    return items[i].get('subtitle', '') if 0 <= i < len(items) else ''


def _item_file(i):
    items = catalogue()
    return (items[i].get('file') or items[i].get('obj', '')) if 0 <= i < len(items) else ''


def build(comp, ctx):
    _custom_pars(comp)
    _constant(comp, 'fighters', FIGHTER_CHANS, 0, 0)
    _constant(comp, 'state', FIGHT_STATE, 0, -150)
    create(comp, 'tableDAT', 'state_table', 200, -150)
    create(comp, 'tableDAT', 'roster', 200, 0)
    ex = create(comp, 'executeDAT', 'director_update', 0, -300)
    ex.text = EXEC_TEXT
    ex.par.framestart = True
    ex.par.active = True
    pe = create(comp, 'parameterexecuteDAT', 'director_pulse', 200, -300)
    pe.text = PAREXEC_TEXT
    setp(pe, op=comp.path, pars='Skip Restart', onpulse=True, valuechange=False)
    _states.pop(comp.path, None)
    update(comp)


# ----------------------------------------------------------------- state

def _rng(comp):
    seed = 0
    try:
        seed = int(comp.parent().par.Seed.eval())
    except Exception:  # noqa: BLE001
        pass
    if not seed and is_film(comp):
        seed = 1   # the film is always repeatable
    # Seed 0 = a different show every run; any other seed replays the same show.
    return random.Random(seed) if seed else random.Random()


def _par(comp, name, default):
    p = getattr(comp.par, name, None)
    return default if p is None else float(p.eval())


def is_film(comp):
    p = getattr(comp.parent().par, 'Film', None)
    return bool(p.eval()) if p is not None else False


def film_info(comp):
    """What the film camera needs: phase, phrase, beat, fight-line angle."""
    st = _states.get(comp.path)
    if st is None:
        return None
    return {'phase': st['phase'], 'pt': st['pt'], 'round': st['round'],
            'phrase': st.get('phrase', ''), 'beat': st.get('beat', 0.0),
            'leader': st.get('leader', 0), 'line': st.get('line', FIGHT_AXIS),
            'winner': st['winner'], 'done': st.get('done', False),
            'last_winner': st.get('last_winner', 0),
            'pose': st.get('pose'), 'hits': st.get('hits', 0)}


def _new_tournament(comp, st):
    n = _par(comp.parent(), 'Filmroster', FILM_ROSTER) if is_film(comp) else _par(
        comp, 'Rostersize', _roster_size())
    n = max(2, min(_roster_size(), int(n)))
    st['done'] = False
    st['rng'] = st.get('rng') or _rng(comp)
    st['n'] = n
    st['status'] = ['crowd'] * n
    st['wins'] = [0] * n
    st['round'] = 0
    st['items'] = [-1, -1]
    a, b = st['rng'].sample(range(n), 2)
    _start_round(comp, st, a, b)


def _start_round(comp, st, a, b):
    st['items'] = [a, b]
    for i in (a, b):
        st['status'][i] = 'fighting'
    st['round'] += 1
    st['winner'] = -1
    st['psl'] = [_base_psl(st, a), _base_psl(st, b)]
    st['hp'] = [1.0, 1.0]
    st['hit'] = [0.0, 0.0]
    st['lunge'] = None
    st['next_lunge'] = CHARGE_LEN   # first hit lands right after the charge
    st['ang'] = 0.0   # start on the diagonal so the charge runs straight
    st['spin'] = st['rng'].choice((-1.0, 1.0))
    st['score'] = _score(st)
    st['accent'] = None
    st['hits'] = st.get('hits', 0)
    _set_phase(st, 0)


def _score(st):
    """The round's phrases: (kind, leader, gesture per beat). Round 1 runs in
    the FILM_PHRASES order; later rounds shuffle all but the closing clash."""
    rng = st['rng']
    kinds = list(FILM_PHRASES[:-1])
    if st['round'] > 1:
        rng.shuffle(kinds)
    score = []
    for kind in kinds + [FILM_PHRASES[-1]]:
        moves, last = [], None
        for _ in range(PHRASE_BEATS):
            last = rng.choice([g for g in GESTURE_NAMES if g != last])
            moves.append(last)
        score.append((kind, rng.randrange(2), moves))
    return score


def _base_psl(st, i):
    return min(7.5, 3.0 + 0.6 * st['wins'][i])


def _set_phase(st, pid):
    st['phase'] = pid
    st['pt'] = 0.0


def _get_state(comp):
    st = _states.get(comp.path)
    if st is None:
        st = {'last': td.absTime.seconds}
        _states[comp.path] = st
        _new_tournament(comp, st)
    return st


def restart(comp):
    _states.pop(comp.path, None)
    _get_state(comp)


def skip(comp):
    st = _get_state(comp)
    st['pt'] = 1e6


def _durations(comp):
    fight = _par(comp, 'Fightsecs', FIGHT)
    if is_film(comp):
        fight = len(FILM_PHRASES) * PHRASE_BEATS * BEAT
    return (_par(comp, 'Titlesecs', TITLE), fight,
            _par(comp, 'Kosecs', KO), _par(comp, 'Countdownsecs', COUNTDOWN), IMPLODE, END)


def _advance(comp, st, dur):
    """Move to the next phase once the current one has run its length."""
    rng = st['rng']
    pid = st['phase']
    if st['pt'] < dur[pid]:
        return
    if pid == 5:
        st['done'] = True   # the film is over; hold the empty ring
        return
    if pid == 4 and is_film(comp):
        _set_phase(st, 5)
        return
    if pid == 0:
        _set_phase(st, 1)
    elif pid == 1:
        hp = st['hp']
        w = rng.randrange(2) if abs(hp[0] - hp[1]) < 1e-6 else (0 if hp[0] > hp[1] else 1)
        st['winner'] = w
        champ, loser = st['items'][w], st['items'][1 - w]
        st['wins'][champ] += 1
        st['wins'][loser] = 0
        st['status'][loser] = 'out'
        st['ko_from'] = _snapshot(st)
        _set_phase(st, 2)
    elif pid == 2:
        _set_phase(st, 3)
    elif pid == 3:
        w = st['winner']
        challengers = [i for i, s in enumerate(st['status']) if s == 'crowd']
        if not challengers:
            _set_phase(st, 4)
            return
        new = rng.choice(challengers)
        items = list(st['items'])
        items[1 - w] = new
        _start_round(comp, st, items[0], items[1])
    else:
        _new_tournament(comp, st)


# ----------------------------------------------------------------- motion

def _snapshot(st):
    return dict(st.get('pose', {}))


def _corner_pose(side):
    """Squared up in the corners, facing each other along FIGHT_AXIS."""
    r = C.ORBIT_RADIUS * CORNER_SCALE * (-1.0 if side == 0 else 1.0)
    return r * math.cos(FIGHT_AXIS), r * math.sin(FIGHT_AXIS)


def _face(px, pz, qx, qz):
    return math.degrees(math.atan2(qx - px, qz - pz))


def _clamp(v):
    return max(-HEAD_LIMIT, min(HEAD_LIMIT, v))


def _stance(t, ph, amp=1.0):
    """Fighting-stance bounce: (rise, sideways sway, forward rock)."""
    a = 2.0 * math.pi * STANCE_HZ * t + ph
    return (amp * 0.11 * abs(math.sin(a)), amp * 0.16 * math.sin(a),
            amp * 0.06 * math.sin(2.0 * a + 0.5))


def _stance_offset(x, z, y, stance, toward, axis=FIGHT_AXIS):
    """Apply a stance to a head at (x, y, z) facing `toward` (+1 = along axis)."""
    ca, sa = math.cos(axis), math.sin(axis)
    dy, side, fwd = stance
    return (x - sa * side + ca * fwd * toward, y + dy, z + ca * side + sa * fwd * toward)


def _land_hit(st, attacker):
    rng = st['rng']
    st['freeze'] = HITSTOP
    st['hits'] = st.get('hits', 0) + 1
    defender = 1 - attacker
    st['hit'][attacker] = 1.0
    st['psl'][defender] = max(0.5, st['psl'][defender] - rng.uniform(0.05, 0.25))
    st['psl'][attacker] = min(8.0, st['psl'][attacker] + rng.uniform(0.05, 0.2))
    st['hp'][defender] = max(0.1, st['hp'][defender] - rng.uniform(*HIT_DAMAGE))


def _fight_motion(st, t, dt, dur_fight):
    """Circling on the stance rhythm: varying orbit speed, feints, lunges."""
    rng = st['rng']
    pt = st['pt']
    # Intensity builds over the fight.
    heat = 0.6 + 0.6 * min(1.0, pt / max(1.0, dur_fight))
    speed = ORBIT_SPEED * st['spin'] * heat * (0.9 + 0.5 * math.sin(t * 0.7) + 0.3 * math.sin(t * 2.3))
    if rng.random() < dt * 0.06:
        st['spin'] = -st['spin']   # change direction now and then
    st['ang'] += speed * dt
    # Full laps, so the heads swap which one is nearer each side camera; the
    # orbit lingers on the diagonals and passes quickly where they line up.
    ang = FIGHT_AXIS + st['ang'] - 0.175 * math.sin(4.0 * st['ang'])
    r = C.ORBIT_RADIUS * FIGHT_SCALE * (1.0 + 0.08 * math.sin(2.0 * math.pi * STANCE_HZ * 0.5 * t))

    # Lunges: one corner darts at the other and lands a hit at the peak.
    lunge = st['lunge']
    if lunge is None and pt >= st['next_lunge']:
        lunge = st['lunge'] = {'who': rng.randrange(2), 't': 0.0,
                               'len': rng.uniform(0.35, 0.6), 'hit': False}
    off = [0.0, 0.0]
    if lunge is not None:
        lunge['t'] += dt
        u = lunge['t'] / lunge['len']
        k = math.sin(math.pi * min(1.0, u)) ** 2
        off[lunge['who']] = 0.85 * k     # attacker closes the gap
        off[1 - lunge['who']] = -0.1 * k   # defender recoils
        if u > 0.5 and not lunge['hit']:
            lunge['hit'] = True
            _land_hit(st, lunge['who'])
        if u >= 1.0:
            st['lunge'] = None
            st['next_lunge'] = pt + rng.uniform(1.55, 3.1) / heat
    shake = max(st['hit'])

    ca, sa = math.cos(ang), math.sin(ang)
    ra, rb = r * (1.0 - off[0]), r * (1.0 - off[1])
    ax, az = -ra * ca, -ra * sa
    bx, bz = rb * ca, rb * sa
    # Constant fighting-stance bounce and sway.
    ax, ay, az = _stance_offset(ax, az, C.HEAD_Y, _stance(t, 0.0), 1.0, ang)
    bx, by, bz = _stance_offset(bx, bz, C.HEAD_Y, _stance(t, 1.9), -1.0, ang)
    ay += 0.1 * off[0]
    by += 0.1 * off[1]
    jit = 6.0 * math.sin(t * 9.0)
    return (ax, ay, az, bx, by, bz, jit, -jit, shake)


def _smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def _gesture(name, u):
    """Gesture offsets at u (0..1 through its beat): out, hold, and back."""
    e = _smooth(u / 0.35) * (1.0 - _smooth((u - 0.7) / 0.3))
    return [v * e for v in GESTURES[name]]


def _film_motion(st, dt, dur_fight):
    """Film choreography for the fight phase. Returns the same tuple as
    _fight_motion and leaves the heads' gesture rotations in st['gest']."""
    rng = st['rng']
    pt = min(st['pt'], dur_fight - 1e-4)
    beat_f = pt / BEAT
    pi = min(int(beat_f // PHRASE_BEATS), len(st['score']) - 1)
    kind, leader, moves = st['score'][pi]
    lb = beat_f - pi * PHRASE_BEATS      # beat within the phrase
    k, u = int(lb), lb - int(lb)
    st.update(phrase=kind, beat=lb, leader=leader)

    # The pair turns slowly as a whole; the clash circles like the live fight.
    st['ang'] += st['spin'] * dt * (ORBIT_SPEED * 0.9 if kind == 'clash' else 0.12)
    ang = FIGHT_AXIS + st['ang']
    st['line'] = ang
    r = C.ORBIT_RADIUS * FIGHT_SCALE

    # Hits: the leader's accent on the last beat, or every other beat of a clash.
    lunge = st['lunge']
    if kind == 'clash':
        due = k % 2 == 0
        who = None
    else:
        due = k == PHRASE_BEATS - 1
        who = leader
    if lunge is None and due and st['accent'] != (pi, k):
        st['accent'] = (pi, k)
        lunge = st['lunge'] = {'who': rng.randrange(2) if who is None else who, 't': 0.0,
                               'len': BEAT * 0.9, 'hit': False,
                               'last': pi == len(st['score']) - 1 and k >= PHRASE_BEATS - 2}
    off = [0.0, 0.0]
    if lunge is not None:
        lunge['t'] += dt
        lu = lunge['t'] / lunge['len']
        e = math.sin(math.pi * min(1.0, lu)) ** 2
        off[lunge['who']] = 0.85 * e
        off[1 - lunge['who']] = -0.1 * e
        if lu > 0.5 and not lunge['hit']:
            lunge['hit'] = True
            _land_hit(st, lunge['who'])
            if lunge.get('last'):
                st['slow'] = SLOWMO_LEN
        if lu >= 1.0:
            st['lunge'] = None

    # Gestures for each head: [rise, side, fwd, turn, nod, tilt].
    zero = [0.0] * 6
    lead = _gesture(moves[k], u) if k < PHRASE_BEATS - 1 else zero
    face_cam = 0.0
    if kind == 'mirror':
        # Same move at the same time, reflected in the plane between them.
        follow = [lead[0], -lead[1], lead[2], -lead[3], lead[4], -lead[5]]
    elif kind == 'canon':
        j = k - CANON_DELAY
        follow = _gesture(moves[j], u) if 0 <= j < PHRASE_BEATS - 1 - CANON_DELAY else zero
        if k >= PHRASE_BEATS - 1 - CANON_DELAY:
            lead = zero   # the leader waits for the echo to finish
    elif kind == 'unison':
        follow = list(lead)
        # Turn out to the camera over the first beat, back before the accent.
        face_cam = _smooth(lb) * (1.0 - _smooth(lb - (PHRASE_BEATS - 2)))
    else:
        lead = follow = zero
    g = [lead, follow] if leader == 0 else [follow, lead]

    ca, sa = math.cos(ang), math.sin(ang)
    bounce = 0.08 * abs(math.sin(math.pi * beat_f))   # lands on every beat
    pos, rot = [], []
    for i, sgn in ((0, -1.0), (1, 1.0)):
        rise, side, fwd, turn, nod, tilt = g[i]
        ri = r * (1.0 - off[i])
        # side is to the head's own left, fwd towards the opponent
        x = sgn * ri * ca - sgn * fwd * ca - sgn * side * sa
        z = sgn * ri * sa - sgn * fwd * sa + sgn * side * ca
        if kind == 'unison':
            # one chorus line: both step the same way, fwd is towards the camera
            x = sgn * ri * ca + face_cam * (side * ca - fwd * sa)
            z = sgn * ri * sa + face_cam * (side * sa + fwd * ca)
        pos += [x, C.HEAD_Y + bounce + rise + 0.1 * off[i], z]
        # A faces +line and B faces -line; the camera side is their left / right.
        rot.append((turn + sgn * 90.0 * face_cam, nod, tilt))
    st['gest'] = rot
    return (pos[0], pos[1], pos[2], pos[3], pos[4], pos[5], 0.0, 0.0, max(st['hit']))


def _corner_motion(st, t, blend=1.0, src=None):
    ax, az = _corner_pose(0)
    bx, bz = _corner_pose(1)
    ax, ay, az = _stance_offset(ax, az, C.HEAD_Y, _stance(t, 0.0), 1.0)
    bx, by, bz = _stance_offset(bx, bz, C.HEAD_Y, _stance(t, 1.9), -1.0)
    if src and blend < 1.0:
        e = blend * blend * (3 - 2 * blend)
        ax, ay, az = (src['a'][i] + (v - src['a'][i]) * e for i, v in enumerate((ax, ay, az)))
        bx, by, bz = (src['b'][i] + (v - src['b'][i]) * e for i, v in enumerate((bx, by, bz)))
    return (ax, ay, az, bx, by, bz, 0.0, 0.0, 0.0)


def _ko_motion(st, t, dur_ko):
    """Loser is knocked up and back towards the ropes and sinks; the winner
    bounces in the middle of its side."""
    (cax, caz), (cbx, cbz) = _corner_pose(0), _corner_pose(1)
    src = st.get('ko_from') or {'a': (cax, C.HEAD_Y, caz), 'b': (cbx, C.HEAD_Y, cbz)}
    w = st['winner']
    u = min(1.0, st['pt'] / max(0.01, dur_ko))
    pa, pb = list(src['a']), list(src['b'])
    win, lose = (pa, pb) if w == 0 else (pb, pa)
    dx, dz = lose[0] - win[0], lose[2] - win[2]
    L = math.hypot(dx, dz) or 1.0
    dx, dz = dx / L, dz / L
    fly = 1.0 - (1.0 - min(1.0, u * 2.0)) ** 3
    lose[0] = _clamp(lose[0] + dx * 1.1 * fly)
    lose[2] = _clamp(lose[2] + dz * 1.1 * fly)
    arc = math.sin(math.pi * min(1.0, u * 1.6))
    lose[1] = C.HEAD_Y + 0.6 * arc - (C.HEAD_Y - C.CANVAS_Y - C.HEAD_RADIUS) * max(0.0, u * 1.6 - 0.6)
    lose[1] = max(C.CANVAS_Y + C.HEAD_RADIUS, lose[1])
    win[1] = C.HEAD_Y + 0.25 * abs(math.sin(2.0 * math.pi * STANCE_HZ * t))
    shake = max(0.0, 1.0 - u * 3.0)
    spin = 720.0 * fly
    ry_off = (0.0, spin) if w == 0 else (spin, 0.0)
    return (pa[0], pa[1], pa[2], pb[0], pb[1], pb[2], ry_off[0], ry_off[1], shake)


def _implode_motion(st, t, dur):
    w = st['winner'] if st['winner'] >= 0 else 0
    u = min(1.0, st['pt'] / dur)
    cx, cz = 0.0, 0.0
    shake = 0.3 + 0.7 * u
    trem = 0.06 * u * math.sin(t * 40.0)
    y = C.HEAD_Y + trem - 0.9 * max(0.0, u - 0.8) / 0.2
    far = st['pose']['b' if w == 0 else 'a']
    if w == 0:
        return (cx + trem, y, cz, far[0], far[1], far[2], 0.0, 0.0, shake)
    return (far[0], far[1], far[2], cx + trem, y, cz, 0.0, 0.0, shake)


# ----------------------------------------------------------------- update

def update(comp):
    st = _get_state(comp)
    now = td.absTime.seconds
    real_dt = max(0.0, min(0.1, now - st['last']))
    dt = real_dt * _par(comp, 'Timescale', 1.0)
    st['last'] = now
    film = is_film(comp)
    if st.get('slow', 0.0) > 0.0:
        st['slow'] -= real_dt   # slow motion after the round's last hit
        dt *= SLOWMO
    st['gest'] = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)]
    if st.get('freeze', 0.0) > 0.0:
        st['freeze'] -= dt   # hitstop: hold every output for a few frames
        return
    dur = _durations(comp)
    st['pt'] += dt
    st['mt'] = st.get('mt', 0.0) + dt
    _advance(comp, st, dur)
    pid = st['phase']
    t = st['mt']   # motion clock; stands still during hitstop
    for i in (0, 1):
        st['hit'][i] = max(0.0, st['hit'][i] - dt * 4.0)

    vis = [1.0, 1.0]
    mog = [0.0, 0.0]
    if pid == 0:
        src = st.get('pose') if st['round'] > 1 else None
        m = _corner_motion(st, t, min(1.0, st['pt'] / max(0.01, dur[0])), src)
        if st['round'] > 1:
            # The challenger drops in from above and fades in.
            new_side = 1 - st.get('last_winner', 0)
            u = min(1.0, st['pt'] / max(0.01, dur[0] * 0.6))
            vis[new_side] = u
            m = list(m)
            x, z = _corner_pose(new_side)
            m[3 * new_side:3 * new_side + 3] = (x, C.HEAD_Y + 1.2 * (1.0 - u) ** 2, z)
    elif pid == 1:
        m = _film_motion(st, dt, dur[1]) if film else _fight_motion(st, t, dt, dur[1])
        if st['pt'] < CHARGE_LEN:
            # Charge: accelerate from the corners into the fight.
            e = (st['pt'] / CHARGE_LEN) ** 2
            c = _corner_motion(st, t)
            m = tuple(c[i] + (m[i] - c[i]) * e if i < 6 else m[i] for i in range(len(m)))
        u = min(1.0, st['pt'] / max(0.01, dur[1]))
        # Both morph into the mog face over the fight.
        mog = [min(1.0, u * 1.3 + 0.1 * st['wins'][st['items'][i]]) for i in (0, 1)]
    elif pid == 2:
        m = _ko_motion(st, t, dur[2])
        w = st['winner']
        mog[w] = 1.0
        mog[1 - w] = max(0.0, 1.0 - st['pt'] / max(0.01, dur[2]))
        vis[1 - w] = max(0.0, 1.0 - max(0.0, st['pt'] / max(0.01, dur[2]) - 0.6) / 0.4)
        k = min(1.0, st['pt'] / 0.6)
        champ_psl = min(8.0, max(st['psl'][w], 5.5 + 0.4 * st['wins'][st['items'][w]]))
        st['psl'][w] += (champ_psl - st['psl'][w]) * k
        st['psl'][1 - w] *= (1.0 - 0.05 * k)
        st['hp'][1 - w] = max(0.0, st['hp'][1 - w] - dt * 0.5)
        st['last_winner'] = w
    elif pid == 3:
        w = st['winner']
        m = list(_corner_motion(st, t, min(1.0, st['pt'] / 1.0), st.get('pose')))
        # The loser stays where it was knocked down (hidden via *_vis).
        rest = st['pose']['a' if w == 1 else 'b']
        m[3 * (1 - w):3 * (1 - w) + 3] = rest
        vis[1 - w] = 0.0
        mog[w] = 1.0
    elif pid == 5:
        m = st['pose']['a'] + st['pose']['b'] + (0.0, 0.0, 0.0)
        vis = [0.0, 0.0]
    else:
        dur_i = dur[4]
        m = _implode_motion(st, t, dur_i)
        w = st['winner'] if st['winner'] >= 0 else 0
        vis[1 - w] = 0.0
        vis[w] = 1.0 - max(0.0, st['pt'] / dur_i - 0.85) / 0.15
        mog[w] = 1.0

    ax, ay, az, bx, by, bz, ja, jb, shake = m
    ax, az, bx, bz = _clamp(ax), _clamp(az), _clamp(bx), _clamp(bz)
    a_ry = _face(ax, az, bx, bz) + ja
    b_ry = _face(bx, bz, ax, az) + jb
    st['pose'] = {'a': (ax, ay, az), 'b': (bx, by, bz)}
    if pid != 1:
        st['phrase'] = ''
        st['line'] = FIGHT_AXIS
    _write(comp.op('fighters'), (ax, ay, az, a_ry, bx, by, bz, b_ry, min(1.0, shake))
           + tuple(st['gest'][0]) + tuple(st['gest'][1]))

    length = dur[pid]
    left = max(0.0, length - st['pt'])
    fight_t = {0: 0.0, 1: st['pt']}.get(pid, dur[1])
    fight_t = min(fight_t, dur[1])
    items = st['items']
    remaining = sum(1 for s in st['status'] if s != 'out')
    vals = {
        'phase_id': pid, 'phase_time': st['pt'], 'phase_left': left,
        'round': st['round'], 'round_time': fight_t, 'round_left': dur[1] - fight_t,
        'countdown': int(math.ceil(left)) if pid == 3 else 0,
        'winner': st['winner'] if pid >= 2 else -1,
        'a_item': items[0], 'b_item': items[1],
        'a_wins': st['wins'][items[0]], 'b_wins': st['wins'][items[1]],
        'a_psl': st['psl'][0], 'b_psl': st['psl'][1],
        'a_hp': st['hp'][0], 'b_hp': st['hp'][1],
        'a_mog': mog[0], 'b_mog': mog[1], 'a_vis': vis[0], 'b_vis': vis[1],
        'a_hit': st['hit'][0], 'b_hit': st['hit'][1], 'remaining': remaining,
    }
    _write(comp.op('state'), [vals[n] for n in FIGHT_STATE])
    _write_tables(comp, st, vals)


def _write(chop, vals):
    if chop is None:
        return
    for i, v in enumerate(vals):
        try:
            setattr(chop.par, 'const{}value'.format(i), float(v))
        except Exception:  # noqa: BLE001
            pass


def psl_tier(score):
    """Looksmaxxing PSL tier label for a 0..8 score."""
    for lim, name in ((1.5, 'SUBHUMAN'), (2.5, 'SUB5'), (3.5, 'LTN'), (4.5, 'MTN'),
                      (5.5, 'HTN'), (6.5, 'CHADLITE'), (7.5, 'CHAD')):
        if score < lim:
            return name
    return 'TERACHAD'


def _write_tables(comp, st, vals):
    t = comp.op('state_table')
    if t is not None:
        rows = [['name', 'value'], ['phase', PHASES[st['phase']]],
                ['phrase', st.get('phrase', '')]]
        rows += [[n, '{:g}'.format(round(float(vals[n]), 3))] for n in FIGHT_STATE]
        rows += [['a_name', _item_name(st['items'][0])], ['b_name', _item_name(st['items'][1])],
                 ['a_tier', psl_tier(vals['a_psl'])], ['b_tier', psl_tier(vals['b_psl'])],
                 ['winner_name', _item_name(st['items'][st['winner']]) if vals['winner'] >= 0 else ''],
                 ['a_short', _item_short(st['items'][0])], ['b_short', _item_short(st['items'][1])],
                 ['a_subtitle', _item_subtitle(st['items'][0])],
                 ['b_subtitle', _item_subtitle(st['items'][1])],
                 ['winner_short', _item_short(st['items'][st['winner']]) if vals['winner'] >= 0 else '']]
        _set_rows(t, rows)
    r = comp.op('roster')
    if r is not None:
        rows = [['id', 'name', 'file', 'status', 'wins']]
        rows += [[str(i), _item_name(i), _item_file(i), s, str(st['wins'][i])]
                 for i, s in enumerate(st['status'])]
        _set_rows(r, rows)


def _set_rows(table, rows):
    """Only touch the DAT when its contents change, so readers cook less."""
    if table.numRows == len(rows) and all(
            table.numCols >= len(row) and [c.val for c in table.row(i)][:len(row)] == row
            for i, row in enumerate(rows)):
        return
    table.clear()
    for row in rows:
        table.appendRow(row)
