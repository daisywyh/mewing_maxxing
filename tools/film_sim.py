#!/usr/bin/env python3
"""Dry run of the film without TouchDesigner: steps the director in film mode
at 25 fps with a stub `td` module and prints the cut list (time, round, phase,
phrase, shot) and the film's length. Fails if the film does not end, or if a
statue leaves the frame during a fight.

    python3 tools/film_sim.py
"""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Par:
    def __init__(self, v):
        self.val = v

    def eval(self):
        return self.val


class Pars:
    pass


class Chop:
    def __init__(self, names):
        self.names = list(names)
        self.par = Pars()

    def values(self):
        return {n: getattr(self.par, 'const{}value'.format(i), 0.0)
                for i, n in enumerate(self.names)}


class Table:
    numRows = numCols = 0

    def clear(self):
        self.rows = []

    def appendRow(self, row):
        self.rows.append(row)


class Comp:
    def __init__(self, path, parent=None, **pars):
        self.path, self._parent, self.ops = path, parent, {}
        self.par = Pars()
        for k, v in pars.items():
            setattr(self.par, k, Par(v))

    def parent(self):
        return self._parent

    def op(self, name):
        return self.ops.get(name)


def main():
    td = types.ModuleType('td')
    td.absTime = types.SimpleNamespace(seconds=0.0)
    td.project = types.SimpleNamespace(folder=ROOT, cookRate=25.0, realTime=False)
    sys.modules['td'] = td
    sys.path.insert(0, os.path.join(ROOT, 'src'))
    from mogoff import director as D, film as F

    root = Comp('/mogoff', Film=True, Filmroster=D.FILM_ROSTER, Seed=0)
    d = Comp('/mogoff/director', root)
    root.ops['director'] = d
    d.ops['fighters'] = Chop(D.FIGHTER_CHANS)
    d.ops['state'] = Chop(D.FIGHT_STATE)
    d.ops['state_table'], d.ops['roster'] = Table(), Table()
    cam = Comp('/mogoff/rig/cam_film')
    root.ops['rig/cam_film'] = cam
    film = Comp('/mogoff/film', root)

    fps, last, frame, bad = F.FILM_FPS, None, 0, 0
    while frame < fps * 60 * 20:
        td.absTime.seconds = frame / fps
        D.update(d)
        F.update(film)
        info = D.film_info(d)
        if info['done']:
            break
        phase = D.PHASES[info['phase']]
        key = (info['round'], phase, info['phrase'], F._mem['shot'])
        if key != last:
            print('{:7.2f}s  round {}  {:9s} {:7s} shot {}'.format(frame / fps, *key))
            last = key
        if phase == 'fight':
            v = d.ops['fighters'].values()
            for w in 'ab':
                xy = F.project((v[w + '_tx'], F.MID_Y, v[w + '_tz']))
                if xy is None or not (0 <= xy[0] <= F.FILM_W and 0 <= xy[1] <= F.FILM_H):
                    bad += 1
        frame += 1
    else:
        sys.exit('film did not end')
    print('length {:.2f}s = {} frames at {:g} fps'.format(frame / fps, frame, fps))
    if bad:
        sys.exit('{} frames with a statue out of frame'.format(bad))


if __name__ == '__main__':
    main()
