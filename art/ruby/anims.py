"""Rigby2D loops for Ruby's poses (run with the rigby2d `run_script` tool).

Prepend `POSE = '<reading|bored|working|done>'` and run against
/mnt/e/rig_projects/ruby/<pose>/<pose>.rigby. Animation names are the app's pose keys:
reading (idle: a standing side stretch, arms overhead, leaning deeper and back while the ponytail
swings), bored (hands on hips, a big yawn), working (taps the tablet in her hand, eyes on it),
done (thumbs up with a wink, the thumb bobs).

The arms of the stretch ride the chest; the chest is bent about the waist with pivot_rotate()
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



WAIST = (470, 455)           # the side bend pivots here
WRIST = {'done': (452, 262),   # pivot of the acting arm bone (canvas px): the thumbs-up arm's shoulder,
         'working': (411, 222)} # the tapping arm's shoulder


def ponytail(a, T, pts):
    keys(a, 'hair', 'rotate', pts)


if POSE == 'reading':        # 4s: two slow breaths, leaning deeper into the stretch each time
    a = anim('reading'); T = 4.0
    breathe(a, T, 0.012, 2)
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.0, -3.2), (2.0, 0), (3.0, -3.2), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (1.1, -1.2), (2.1, 0.4), (3.1, -1.2), (T, 0)])
    ponytail(a, T, [(0, 0), (0.6, 0), (1.3, 3.0), (2.4, -1.5), (3.3, 3.0), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (1.0, (1.04, 1.08)), (2.0, (1, 1)), (3.0, (1.04, 1.08)), (T, (1, 1))])
    blink(a, 2.2, 0.16)
elif POSE == 'bored':        # 4s: hands on hips, a long yawn, head lolls back, ponytail sways
    a = anim('bored'); T = 4.0
    breathe(a, T, 0.022, 1)
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (1.5, 1.2), (2.8, -0.6), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (1.4, 2.5), (2.6, 1.0), (3.4, -0.6), (T, 0)])
    ponytail(a, T, [(0, 0), (1.6, -2.5), (2.8, 1.0), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (0.9, (1.06, 1.22)), (1.9, (1.06, 1.25)), (2.7, (0.92, 0.7)), (3.3, (0.96, 0.88)), (T, (1, 1))])
elif POSE == 'working':      # 3s: the finger taps the tablet twice and swipes; eyes follow
    a = anim('working'); T = 3.0
    breathe(a, T, 0.008, 1)
    keys(a, 'head', 'rotate', [(0, 0), (0.8, -1.0), (1.6, -0.4), (2.3, -1.2), (T, 0)])
    pupils(a, [(0, (0, 0)), (0.5, (-1.0, 1.0)), (1.2, (0.5, 1.5)), (2.0, (1.5, 1.0)), (2.6, (0, 0.5)), (T, (0, 0))])
    w = WRIST.get('working')
    if w:
        # two taps (the finger dips onto the screen), then a swipe across it
        pivot_rotate(a, 'hand_r', w, [(0, 0), (0.22, -2.6), (0.38, 0), (0.7, -2.6), (0.86, 0),
                                      (1.3, -2.2, (-1.5, 0)), (1.75, -2.2, (1.5, 0)), (2.1, 0), (T, 0)])
    ponytail(a, T, [(0, 0), (1.5, 1.0), (T, 0)])
    blink(a, 2.4, 0.16)
elif POSE == 'done':         # 2.4s: thumbs up bobs twice, chatty smile, a little bounce
    a = anim('done'); T = 2.4
    keys(a, 'chest', 'scale', [(0, (1, 1)), (0.6, (1.012, 1.004)), (1.2, (1, 1)), (1.8, (1.012, 1.004)), (T, (1, 1))])
    pivot_rotate(a, 'chest', WAIST, [(0, 0), (0.6, 1.0), (1.2, 0), (1.8, 1.0), (T, 0)])
    keys(a, 'head', 'rotate', [(0, 0), (0.6, 2.0), (1.2, 0.6), (1.8, 2.0), (T, 0)])
    w = WRIST.get('done')
    if w:
        pivot_rotate(a, 'hand_r', w, [(0, 0), (0.3, 6, (0, -4)), (0.6, 0), (1.2, 0), (1.5, 6, (0, -4)), (1.8, 0), (T, 0)])
    keys(a, 'mouth', 'scale', [(0, (1, 1)), (0.3, (1.05, 1.2)), (0.6, (0.98, 0.9)), (0.9, (1.05, 1.18)), (1.3, (1, 1)), (T, (1, 1))], 'linear')
    ponytail(a, T, [(0, 0), (0.7, -2.0), (1.3, 1.0), (1.9, -2.0), (T, 0)])
print([(x.name if hasattr(x, 'name') else x) for x in rigby.animations()])
