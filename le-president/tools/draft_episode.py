#!/usr/bin/env python3
"""Script + voice-over timings + episode bible  ->  episode JSON (full timeline draft).

usage: draft_episode.py episodes/ep01-bible.json src/episodes/<id>.json [--audio public/] [--bed bed.wav]

The bible is the director's high-level intent (which sentences happen in which set, with which cast,
in which mood, plus names / places to label). This tool does the rest with the reference editing
grammar: one or two shots per sentence, wide -> medium -> close rhythm, push-ins with handheld drift,
characters that walk in, look around and react, name pills on first mention, typed date cards,
location pills, white flash on every change of set or era. Output is plain data: edit it by hand,
then render it with the EpisodePlayer (composition "Ep-<id>")."""
import json, math, os, re, subprocess, sys

# ---- rig knowledge the planner needs (mirrors characters/models.ts) ----
MODEL = {  # height px at character plane, head centre fraction, head half-height (model units), name-pill head factor
    'mobutu-old':       dict(h=560, hf=0.868, hh=92,  pill=1.16, arms='cane'),
    'mobutu-president': dict(h=565, hf=0.868, hh=92,  pill=1.16, arms='rest'),
    'mobutu-adult':     dict(h=565, hf=0.868, hh=92,  pill=1.16, arms='rest'),
    'mobutu-young':     dict(h=560, hf=0.868, hh=92,  pill=1.05, arms='rest'),
    'mobutu-soldier':   dict(h=560, hf=0.868, hh=92,  pill=1.12, arms='behind'),
    'mobutu-teen':      dict(h=500, hf=0.845, hh=112, pill=1.05, arms='rest'),
    'mobutu-child':     dict(h=420, hf=0.770, hh=168, pill=1.05, arms='rest'),
    'mobutu-baby':      dict(h=300, hf=0.720, hh=225, pill=1.10, arms='rest'),
    'father':           dict(h=560, hf=0.868, hh=92,  pill=1.10, arms='rest'),
    'mama-yemo':        dict(h=560, hf=0.868, hh=92,  pill=1.22, arms='rest'),
    'woman':            dict(h=540, hf=0.868, hh=92,  pill=1.22, arms='basin'),
    'man':              dict(h=560, hf=0.868, hh=92,  pill=1.10, arms='rest'),
    'kid':              dict(h=300, hf=0.770, hh=168, pill=1.05, arms='rest'),
}
SETS = {  # ground line, legal camera x range for a zoom-1 frame, character marks, default facing, wide-shot centre y, grade
    'palace':  dict(y=1010, xr=(700, 1260), marks=[1430, 1250], facing=-1, wy=560, grade=0.9, props=[{"type": "desk", "x": 620, "y": 965, "s": 0.85}]),
    'village': dict(y=935, xr=(460, 2440), marks=[1000, 1750, 2450, 1250, 2000], facing=1, wy=560, grade=0.5, props=[]),
}
MOODS = [  # keyword -> expression (first match wins), else scene mood
    ('sad', r"meurt|mort|effondr|quitter|abandonn|lourde|renvoy|difficile|change\b|pas toujours"),
    ('angry', r"contest|turbulent|supportes difficilement"),
    ('surprised', r"fugue|bouleverse|imagine-toi|personne n'imagine"),
    ('stern', r"pouvoir|armée|dirig|autorité|discipline|général|ordre|hiérarchie|contrôle|dominé"),
    ('pensive', r"observ|comprends|découvr|apprends|grandis"),
    ('happy', r"nais|naît|mère|joie|prénom"),
]
DATE = re.compile(r"(?:\b(\d{1,2}) ([a-zéû]+) )?\b(1[89]\d\d)\b", re.I)


def rnd(i):
    x = math.sin(i * 127.1 + 311.7) * 43758.5453
    return x - math.floor(x)


def r2(v):
    return round(v, 2)


def mood_of(text, dflt):
    for m, rx in MOODS:
        if re.search(rx, text, re.I):
            return m
    return dflt


def main():
    bible_path, out_path = sys.argv[1], sys.argv[2]
    audio_dir = sys.argv[sys.argv.index('--audio') + 1] if '--audio' in sys.argv else 'public'
    bed = sys.argv[sys.argv.index('--bed') + 1] if '--bed' in sys.argv else None
    B = json.load(open(bible_path))
    base = os.path.dirname(bible_path)
    S = json.load(open(os.path.join(base, B['sentences'])))
    a, b = B['range']
    T0 = S[a]['t0']
    scenes = sorted(B['scenes'], key=lambda s: s['from'])
    scene_of = lambda i: [s for s in scenes if s['from'] <= i][-1]

    shots, flashes = [], []
    named = set()
    prev_key, shot_n, scene_shot = None, 0, 0
    loc_text = None
    for i in range(a, b + 1):
        sc = scene_of(i)
        st = SETS[sc['set']]
        cast = sc['cast']
        si = scenes.index(sc)
        mark = st['marks'][si % len(st['marks'])]
        facing = st['facing']
        key = (sc['set'], cast[0], si)
        new_scene = key != prev_key
        if new_scene and prev_key is not None:
            if (sc['set'], cast[0]) != prev_key[:2]:
                flashes.append([r2(S[i]['t0'] - T0), 0.65])
            scene_shot = 0
        if new_scene:
            loc_text = sc.get('location', loc_text)
            scene_t0 = S[i]['t0'] - T0
        prev_key = key
        text = S[i]['text']
        t0, t1 = S[i]['t0'] - T0, S[i]['t1'] - T0
        if i == b:
            t1 += 0.6
        cuts = [t0, t1] if t1 - t0 <= 4.5 else [t0, (t0 + t1) / 2, t1]
        mood = mood_of(text, sc.get('mood', 'neutral'))
        for place, label in B.get('places', {}).items():
            if place.lower() in text.lower() and not sc.get('location'):
                loc_text = label
        for k in range(len(cuts) - 1):
            f, to = cuts[k], cuts[k + 1]
            d = to - f
            kind = 'wide' if scene_shot == 0 else ['medium', 'close', 'medium', 'wide', 'close'][(scene_shot - 1) % 5]
            if d < 1.6 and kind == 'wide':
                kind = 'medium'
            main = cast[0]
            m = MODEL[main]
            h, gy = m['h'], st['y']
            # ---- acting: main character
            walk_in = scene_shot == 0 and d > 1.8
            if walk_in:
                x_tr = [[r2(scene_t0), mark - 300 * facing], [r2(min(f + 2.4, to - 0.3)), mark, 'out']]
                actor = dict(model=main, x=x_tr, y=gy, height=h, facing=facing, action='walk',
                             move=[[r2(min(f + 2.0, to - 0.7)), 1], [r2(min(f + 2.5, to - 0.2)), 0]])
            else:
                actor = dict(model=main, x=mark, y=gy, height=h, facing=facing)
            sd = shot_n * 7 + i
            ta, tb = rnd(sd) * 0.8 - 0.4, rnd(sd + 1) * 0.8 - 0.3
            actor['turn'] = [[r2(f + d * 0.25), r2(ta)], [r2(f + d * 0.6), r2(tb)]]
            actor['look'] = [[r2(f + d * 0.2), r2(max(-1, min(1, ta * 1.8)))], [r2(f + d * 0.55), r2(max(-1, min(1, tb * 1.8)))]]
            actor['expr'] = [[0, sc.get('mood', 'neutral')], [r2(f + 0.15), mood]]
            actor['arms'] = m['arms']
            actor['seed'] = 11 + si
            actors = [actor]
            # secondary cast faces the main character and reacts
            for j, other in enumerate(cast[1:]):
                om = MODEL[other]
                ox = mark + facing * (330 + 120 * j)
                intro = any(n in text and v['model'] == other for n, v in B['names'].items())
                actors.append(dict(model=other, x=ox, y=gy - 15, height=om['h'], facing=-facing, arms=om['arms'],
                                   gesture=[[0, 'none'], [r2(f + 0.3), 'wave'], [r2(min(to, f + 2.0)), 'none']] if intro else 'none',
                                   expr=[[0, 'neutral'], [r2(f + 0.2), 'happy' if mood != 'sad' else 'sad']], turn=0.25, look=0.6, seed=20 + j))
                if intro:
                    actor['look'] = [[r2(f + 0.3), r2(0.9 * facing * 1)]]  # main looks at the newcomer
                    actor['turn'] = [[r2(f + 0.3), 0.45]]
            # ---- camera grammar
            ax_end = mark
            if kind == 'wide':
                cx0 = max(st['xr'][0], min(st['xr'][1], mark - 200 * facing))
                cam = [[r2(f), cx0, st['wy'], 1.0], [r2(to), max(st['xr'][0], min(st['xr'][1], cx0 + 120 * facing)), st['wy'] + 30, 1.12]]
                shake = 0.45
            elif kind == 'medium':
                z = 1080 * 0.78 / (0.72 * h)
                cy = gy - h * 0.66
                cam = [[r2(f), ax_end - 20 * facing, cy, r2(z)], [r2(to), ax_end, cy - 10, r2(z * 1.1)]]
                shake = 0.5
            else:
                z = 0.42 * 1080 / (2 * m['hh'] * h / 1000)
                cy = gy - h * m['hf'] + (m['hh'] * h / 1000) * 0.15
                cam = [[r2(f), ax_end, r2(cy), r2(z)], [r2(to), ax_end + 6, r2(cy + 4), r2(z * 1.08)]]
                shake = 0.35
            if len(cast) > 1 and kind != 'wide':  # two-shot: frame both
                mid = mark + facing * 180
                z = 1080 * 0.7 / (h * 1.05)
                cam = [[r2(f), mid, gy - h * 0.58, r2(z)], [r2(to), mid, gy - h * 0.6, r2(z * 1.08)]]
            # ---- overlays
            ov = []
            if loc_text:
                ov.append(dict(type='location', text=loc_text, at=r2(f + 0.2) if scene_shot == 0 else -10))
            for n, v in B['names'].items():
                if n.lower() in text.lower() and n not in named and k == 0:
                    idx = next((q for q, ac in enumerate(actors) if ac['model'] == v['model']), None)
                    pill = dict(type='name', text=v['label'], at=r2(f + 0.45))
                    if v.get('sub'):
                        pill['sub'] = v['sub']
                    if idx is not None:
                        pill['actor'], pill['head'] = idx, MODEL[v['model']]['pill']
                    else:
                        pill['pos'] = [960, 820]
                    ov.append(pill)
                    named.add(n)
            dm = DATE.search(text)
            if dm and k == 0:
                ov.append(dict(type='date', text=dm.group(0).upper(), at=r2(f + 0.2), out=r2(t1 - 0.1)))
            shot = dict(id=f"{i:03d}{'abc'[k]}-{kind}", **{'from': r2(f), 'to': r2(to)}, set=sc['set'], grade=st['grade'],
                        shake=shake, camera=cam, actors=actors, overlays=ov)
            if st['props'] and kind == 'wide':
                shot['props'] = st['props']
            if sc.get('missing_set'):
                shot['todo'] = f"décor à créer : {sc['missing_set']}"
            shots.append(shot)
            shot_n += 1
            scene_shot += 1

    dur = r2(S[b]['t1'] - T0 + 0.6)
    ep_id = B['id']
    vo = f"vo_{ep_id}.wav"
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(T0), '-t', str(dur), '-i', B['source_audio'], '-vn', '-ac', '2', '-ar', '48000',
                    os.path.join(audio_dir, vo)], check=True)
    audio = {"vo": vo}
    if bed:
        bed_out = f"bed_{ep_id}.wav"
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(T0), '-t', str(dur), '-i', bed, '-ac', '2', '-ar', '48000',
                        os.path.join(audio_dir, bed_out)], check=True)
        audio.update(bed=bed_out, bedVolume=0.5)
    ep = dict(id=ep_id, title=B['title'], fps=30, width=1920, height=1080, duration=dur, audio=audio,
              sentences=[dict(t0=r2(S[i]['t0'] - T0), t1=r2(S[i]['t1'] - T0), text=S[i]['text']) for i in range(a, b + 1)],
              shots=shots, flashes=flashes, fadeOut=0.5)
    json.dump(ep, open(out_path, 'w'), ensure_ascii=False, indent=1)
    print(f"{len(shots)} shots, {dur}s, {len(flashes)} flashes -> {out_path}")
    todo = sorted({s['todo'] for s in shots if 'todo' in s})
    for t in todo:
        print('TODO', t)


if __name__ == '__main__':
    main()
