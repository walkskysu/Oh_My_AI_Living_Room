"""Rigby2D loops for Nova's poses (run with the rigby2d `run_script` tool).

Prepend `POSE = '<reading|bored|working|done>'` and run against
/mnt/e/rig_projects/nova/<pose>/<pose>.rigby. Animation names are the app's pose keys:
reading (idle: cross-legged, playing on the controller: leans into the game left and right, eyes
dart, cheers), bored (one fist stretched up, a big yawn), working (looks things up on her phone,
eyes scanning, small nods), done (V sign with a wink, the hand bobs, chatty smile).

Arms, controller and phone ride the chest; the chest leans about the waist with pivot_rotate()
(each rotate key gets a translate key in the parent's frame that keeps the pivot in place), so it
works wherever autorig put the bone. Canvas px -> world: x - 512, 1024 - y.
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


def head_sway(a, pts, hair_lag=0.12, hair_amount=0.5):
    """Head rotation; the ponytail trails it a little."""
    keys(a, 'head', 'rotate', pts)
    T = pts[-1][0]
    keys(a, 'hair', 'rotate', [(min(T, t + hair_lag) if t > 0 else 0, -hair_amount * v) for t, v in pts])


def pivot_rotate(a, bone, pivot, pts, curve=EIO):
    """Rotate `bone` about canvas point `pivot`: pts = [(t, degrees) or (t, degrees, (dx, dy))],
    dx/dy an extra world offset (screen px, y down) added on top."""
    if bone not in NAMES:
        return
    b = rigby.bone(bone); w = b.world; pw = b.parent.world
    px, py = pivot[0] - 512, 1024 - pivot[1]
    vx, vy = px - w['x'], py - w['y']
    phi = math.radians(pw['rotation'])
    for p in pts:
        t, deg = p[0], p[1]; ex, ey = p[2] if len(p) > 2 else (0, 0)
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        dx = vx - (c * vx - s * vy) + ex
        dy = vy - (s * vx + c * vy) - ey
        lx = (math.cos(-phi) * dx - math.sin(-phi) * dy) / pw['scale_x']
        ly = (math.sin(-phi) * dx + math.cos(-phi) * dy) / pw['scale_y']
        a.key(bone, 'rotate', t, deg, curve)
        a.key(bone, 'translate', t, (lx, ly), curve)


def pupils(a, pts, curve=EIO):
    """Both irises look by (dx, dy) screen px (eye bones point screen-right)."""
    for p in ('pupil_r', 'pupil_l'):
        keys(a, p, 'translate', [(t, (dx, -dy)) for t, (dx, dy) in pts], curve)



WAIST = (490, 735)            # she sits cross-legged: the upper body leans about here
SHOULDER = {'bored': (440, 420),   # the raised arm turns about its shoulder (canvas px)
            'done': (400, 640)}


def hair(a, pts):
    keys(a, 'hair', 'rotate', pts)


if POSE == 'reading':        # 3.2s: leans into the game left, right, a little bounce on a button mash
    a = anim('reading'); T = 3.2
    breathe(a, T, 0.010, 2)
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (0.7, 2.2), (1.3, 0.4, (0, -3)), (1.5, 0.4), (1.7, 0.4, (0, -3)),
                                     (1.9, 0.4), (2.5, -2.0), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (0.8, -1.6), (1.6, 0.2), (2.6, 1.8), (T, 0)])
    pupils(a, [(0, (0, 0)), (0.5, (-2.0, 0)), (1.0, (-2.0, 0)), (1.3, (1.0, -0.5)), (2.0, (2.0, 0)), (2.6, (2.0, 0)), (T, (0, 0))])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (1.4, (1.06, 1.22)), (1.6, (1, 0.95)), (1.8, (1.06, 1.22)), (2.1, (1, 1)), (T, (1, 1))])
    hair(a, [(0, 0), (0.9, -1.2), (2.7, 1.2), (T, 0)])
    blink(a, 2.2, 0.16)
elif POSE == 'bored':        # 4s: fist up, a long yawn, the raised arm sways, head lolls
    a = anim('bored'); T = 4.0
    breathe(a, T, 0.022, 1)
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.5, -1.2), (2.8, 0.6), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (1.4, -2.5), (2.6, -1.0), (3.4, 0.6), (T, 0)])
    s = SHOULDER['bored']
    pivot_rotate(a, 'hand_r', s, [(0, 0), (1.2, 4), (2.4, -2), (3.3, 2), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (0.9, (1.06, 1.22)), (1.9, (1.06, 1.25)), (2.7, (0.92, 0.7)), (3.3, (0.96, 0.88)), (T, (1, 1))])
    hair(a, [(0, 0), (1.6, 1.5), (2.8, -0.8), (T, 0)])
elif POSE == 'working':      # 3s: reads on the phone, eyes scan down the screen, small nods
    a = anim('working'); T = 3.0
    breathe(a, T, 0.008, 1)
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.5, 0.8), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (0.6, 1.0), (1.0, 0.2), (1.6, 1.0), (2.0, 0.2), (T, 0)])
    pupils(a, [(0, (-1.5, 0.5)), (0.5, (1.0, 0.5)), (0.7, (-1.5, 1.2)), (1.2, (1.0, 1.2)), (1.4, (-1.5, 1.8)),
               (1.9, (1.0, 1.8)), (2.4, (0, 0.5)), (T, (-1.5, 0.5))])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (1.6, (1.03, 1.06)), (T, (1, 1))])
    hair(a, [(0, 0), (1.5, -0.8), (T, 0)])
    blink(a, 2.5, 0.16)
elif POSE == 'done':         # 2.4s: V sign bobs twice, head tilts, chatty smile
    a = anim('done'); T = 2.4
    keys(a, 'chest', 'scale', [(0, (1, 1)), (0.6, (1.012, 1.004)), (1.2, (1, 1)), (1.8, (1.012, 1.004)), (T, (1, 1))])
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (0.6, -1.0), (1.2, 0), (1.8, -1.0), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (0.6, 2.4), (1.2, 0.8), (1.8, 2.4), (T, 0)])
    s = SHOULDER['done']
    pivot_rotate(a, 'hand_r', s, [(0, 0), (0.3, -4, (0, -3)), (0.6, 0), (1.2, 0), (1.5, -4, (0, -3)), (1.8, 0), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (0.3, (1.05, 1.2)), (0.6, (0.98, 0.9)), (0.9, (1.05, 1.18)), (1.3, (1, 1)), (T, (1, 1))], 'linear')
    hair(a, [(0, 0), (0.7, 1.5), (1.3, -0.6), (1.9, 1.5), (T, 0)])
print([(x.name if hasattr(x, 'name') else x) for x in rigby.animations()])
