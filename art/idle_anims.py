"""Rigby2D loops for every character's idle ("bored") pose (run with the rigby2d `run_script` tool).

Prepend `CHAR = '<iris|poppy|claire|melody|ruby|nova>'` and run against
/mnt/e/rig_projects/<char>/idle/idle.rigby. The animation is named `bored` (the app's pose key):
  iris    cheek on her hand, daydreaming: head rocks on the hand, eyes drift up and around, slow blinks
  poppy   brush balanced on her pouting upper lip: the brush seesaws, head bobs to keep it up
  claire  coffee mug in both hands, eyes closed, savouring it: slow deep breaths, a sip, contented nod
  melody  humming, wagging her raised index finger to the beat, head bobbing, foot tapping
  ruby    drinking from her water bottle: head and bottle tip back together in gulps, then a breath
  nova    blowing bubble gum: the bubble swells, pops, and she starts again

Every pose's image comes from that character's make_edit.py (prompts in workflows/edit_idle_*.json),
aligned with align.py / tools/align_pose.py, split by See-through, cleaned by tools/build_psd.py
(+ split_layer.py for the moving part) and rigged by autorig with IK off.

pivot_rotate() / pivot_scale() turn or scale a bone about any canvas point (each key gets a
translate key that keeps the pivot in place), so they work wherever autorig put the bone.
Canvas px -> world: x - 512, 1024 - y.
"""
import math
import rigby
EIO = 'ease_in_out'
NAMES = {b.name for b in rigby.bones()}


def anim(name):
    if name not in [(a.name if hasattr(a, 'name') else a) for a in rigby.animations()]:
        rigby.add_animation(name)
    return rigby.animation(name)


def keys(a, bone, ch, pts, curve=EIO):
    if bone not in NAMES:
        return
    for t, v in pts:
        a.key(bone, ch, t, v, curve)


def blink(a, t, d=0.18, low=0.1):
    for eye in ('eye_r', 'eye_l'):
        keys(a, eye, 'scale', [(t, (1, 1)), (t + d / 2, (1, low)), (t + d, (1, 1))], 'linear')


def breathe(a, T, amount=0.012, n=1):
    pts = []
    for i in range(n):
        t0 = T * i / n
        pts += [(t0, (1, 1)), (t0 + T / n / 2, (1 + amount, 1 + amount * 0.4))]
    pts.append((T, (1, 1)))
    keys(a, 'chest', 'scale', pts)


def _local(bone, dx, dy):
    """World offset (screen px, y down) -> translate in the bone's parent frame."""
    pw = rigby.bone(bone).parent.world
    phi = math.radians(pw['rotation'])
    dy = -dy
    return ((math.cos(-phi) * dx - math.sin(-phi) * dy) / pw['scale_x'],
            (math.sin(-phi) * dx + math.cos(-phi) * dy) / pw['scale_y'])


def pivot_rotate(a, bone, pivot, pts, curve=EIO):
    """Rotate `bone` about canvas point `pivot`: pts = [(t, degrees) or (t, degrees, (dx, dy))],
    dx/dy an extra offset (screen px, y down) added on top."""
    if bone not in NAMES:
        return
    w = rigby.bone(bone).world
    vx, vy = pivot[0] - 512 - w['x'], 1024 - pivot[1] - w['y']
    for p in pts:
        t, deg = p[0], p[1]; ex, ey = p[2] if len(p) > 2 else (0, 0)
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        dx = vx - (c * vx - s * vy) + ex
        dy = vy - (s * vx + c * vy) - ey          # world y up -> screen y down
        a.key(bone, 'rotate', t, deg, curve)
        a.key(bone, 'translate', t, _local(bone, dx, -dy), curve)


def pivot_scale(a, bone, pivot, pts, curve=EIO):
    """Scale `bone` uniformly about canvas point `pivot`: pts = [(t, factor)]."""
    if bone not in NAMES:
        return
    w = rigby.bone(bone).world
    vx, vy = pivot[0] - 512 - w['x'], 1024 - pivot[1] - w['y']
    for t, f in pts:
        a.key(bone, 'scale', t, (f, f), curve)
        a.key(bone, 'translate', t, _local(bone, vx * (1 - f), -vy * (1 - f)), curve)


def pupils(a, pts, curve=EIO):
    """Both irises look by (dx, dy) screen px (eye bones point screen-right)."""
    for p in ('pupil_r', 'pupil_l'):
        keys(a, p, 'translate', [(t, (dx, -dy)) for t, (dx, dy) in pts], curve)


def hair(a, pts):
    keys(a, 'hair', 'rotate', pts)


a = anim('bored')

if CHAR == 'iris':           # 6s: head rocks on the hand under her cheek, eyes drift, slow blinks
    T = 6.0
    HAND = (490, 290)        # where her cheek rests on her hand
    breathe(a, T, 0.012, 2)
    pivot_rotate(a, 'head', HAND, [(0, 0), (1.6, -1.6), (3.2, 0.4), (4.6, -0.8), (T, 0)])
    pupils(a, [(0, (0, 0)), (0.8, (2.5, -1.5)), (2.0, (2.5, -1.5)), (2.6, (-1.5, -2.0)), (3.8, (-1.5, -2.0)),
               (4.6, (0.5, -0.5)), (T, (0, 0))])
    keys(a, 'brow_r', 'translate', [(0, (0, 0)), (1.0, (1.5, 0)), (2.4, (0, 0)), (3.0, (1.5, 0)), (4.2, (0, 0)), (T, (0, 0))])
    keys(a, 'brow_l', 'translate', [(0, (0, 0)), (1.0, (1.5, 0)), (2.4, (0, 0)), (3.0, (1.5, 0)), (4.2, (0, 0)), (T, (0, 0))])
    hair(a, [(0, 0), (1.8, 0.8), (3.6, -0.6), (T, 0)])
    blink(a, 2.3, 0.26); blink(a, 5.2, 0.26)

elif CHAR == 'poppy':        # 4s: pouting, taps the brush against her lips (fist + brush: hand_r), head bobs
    T = 4.0
    WRIST = (430, 240)       # the fist holding the brush turns about here
    breathe(a, T, 0.010, 2)
    keys(a, 'head', 'rotate', [(0, 0), (0.8, 1.2), (1.6, -0.4), (2.4, 1.4), (3.2, -0.6), (T, 0)])
    taps = [(0, 0)]
    for t0 in (0.4, 0.75, 2.2, 2.55, 2.9):          # two taps, a pause, three taps
        taps += [(t0, 0), (t0 + 0.12, 2.2), (t0 + 0.3, 0)]
    taps.append((T, 0))
    pivot_rotate(a, 'hand_r', WRIST, taps, 'linear')
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (1.2, (0.9, 1.1)), (2.0, (1, 1)), (3.4, (0.9, 1.1)), (T, (1, 1))])
    pupils(a, [(0, (-1.0, 0)), (1.0, (-2.0, 0.5)), (2.0, (1.0, -0.5)), (3.0, (-2.0, 0.5)), (T, (-1.0, 0))])
    hair(a, [(0, 0), (1.0, -1.0), (2.6, 1.0), (T, 0)])
    blink(a, 3.4, 0.16)

elif CHAR == 'claire':       # 5s: savours the coffee: deep breath in over the mug, a sip, contented nod
    T = 5.0
    WAIST = (420, 600)       # she sits: the upper body (and the mug in her hands) leans about here
    keys(a, 'chest', 'scale', [(0, (1, 1)), (1.4, (1.022, 1.008)), (2.0, (1.022, 1.008)), (3.0, (1, 1)), (T, (1, 1))])
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.4, -0.8), (2.6, 0.6, (0, -2)), (3.4, 0.6), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (1.4, 1.2), (2.6, -0.8), (3.2, 0.3), (3.8, -0.5), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (1.4, (1.1, 1.05)), (2.6, (0.9, 0.9)), (3.4, (1.1, 1.05)), (T, (1, 1))])
    hair(a, [(0, 0), (1.6, -1.0), (3.0, 0.8), (T, 0)])

elif CHAR == 'melody':       # 2.67s (two bars at 90 BPM): finger wags to the beat, head bobs, foot taps
    T = 8 * 60 / 90 / 2
    B = T / 4                # one beat
    WRIST = (256, 312)       # the raised hand (hand_r, cut at the cuff) wags about here
    KNEE = (585, 490)        # the crossed leg's knee
    breathe(a, T, 0.008, 1)
    pivot_rotate(a, 'hand_r', WRIST, [(i * B, (-7 if i % 2 else 7)) for i in range(4)] + [(T, 7)])
    keys(a, 'head', 'rotate', [(i * B, (-2.2 if i % 2 else 2.2)) for i in range(4)] + [(T, 2.2)])
    pivot_rotate(a, 'shin_l', KNEE, sum([[(i * B, 0), (i * B + B / 2, 2.5)] for i in range(4)], []) + [(T, 0)])
    hair(a, [(i * B, (1.2 if i % 2 else -1.2)) for i in range(4)] + [(T, -1.2)])
    blink(a, 1.9, 0.16)

elif CHAR == 'ruby':         # 4s: two gulps with the head and bottle tipping back, then a breath out
    T = 4.0
    NECK = (535, 200)        # the head tips back about here
    SHOULDER = (440, 228)    # the drinking arm + bottle (hand_r) turn about here, less, so the bottle stays at her lips
    breathe(a, T, 0.016, 1)
    tilt = [(0, 0), (0.5, -3), (0.8, -2), (1.3, -4.5), (1.6, -3.5), (2.6, 0), (T, 0)]
    pivot_rotate(a, 'head', NECK, tilt)
    pivot_rotate(a, 'hand_r', SHOULDER, [(t, v * 0.6) for t, v in tilt])
    keys(a, 'hair', 'rotate', [(0, 0), (1.4, 3), (2.8, -1.5), (T, 0)])

elif CHAR == 'nova':         # 4s: the bubble swells, pops, she chews and starts again
    T = 4.0
    MOUTH = (605, 347)       # where the bubble (on the `nose` bone) leaves her lips (canvas px)
    WAIST = (490, 735)
    breathe(a, T, 0.012, 2)
    # swells slowly, pops in one frame (down to a speck of gum on her lips), then starts again
    pivot_scale(a, 'nose', MOUTH, [(0, 0.06), (0.5, 0.25), (2.2, 1.0), (2.42, 1.08), (2.5, 0.02),
                                     (3.3, 0.02), (T, 0.06)], 'linear')
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.2, -0.6), (2.5, 0.3), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (2.2, 1.2), (2.5, -1.5), (2.8, 0.6), (3.4, 0.2), (T, 0)])
    pupils(a, [(0, (0, 0)), (1.5, (1.0, 0.5)), (2.4, (1.0, 0.5)), (2.55, (0, -1)), (3.2, (0, 0)), (T, (0, 0))])
    hair(a, [(0, 0), (2.5, -1.5), (3.2, 0.8), (T, 0)])
    blink(a, 2.5, 0.2, 0.05)

print(CHAR, [(x.name if hasattr(x, 'name') else x) for x in rigby.animations()])
