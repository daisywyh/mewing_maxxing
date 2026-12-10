"""hud plug-in: MOG OFF title, fight clock, PSL health bars with fighter
nameplates, winner text and the post-fight countdown, as hud/out1..out4
(1280x1280, premultiplied alpha, laid over each cube face after the PS1 post).

The scoreboard is a light overlay (a soft top scrim, no solid panel) so the 3D
scene shows through behind it.

Fight state comes from the director (docs/ARCHITECTURE.md, "Fight state"):
director/state CHOP (phase_id, phase_time/left, round_left, winner, a_psl,
b_psl, round) and director/state_table (a_name, b_name).
Without director/state the HUD runs its own
demo fight loop so it can be developed and checked on its own.

Network inside hud/:
  txt_*    Text TOPs (white masks)      sty_*  GLSL: gradient fill, outlines
  face1..4 GLSL: bars + placed texts    out1..4  Null TOPs (the contract)
Face 1/2 show fighter A on the left, faces 3/4 fighter B (matches the rig).
"""
import math
import random

import td

from . import config as C
from .rig import face_transform
from .util import create, setp, Expr, wire, log

RES = 1280
PSL_MAX = 8.0
INTRO, FIGHT, RESULT, COUNTDOWN, IMPLODE = 0, 1, 2, 3, 4
DEMO_DUR = {INTRO: 4.0, FIGHT: 60.0, RESULT: 4.0, COUNTDOWN: 5.0}
DEMO_NAMES = ('CERAMIC VASE', 'LEATHER LOAFER', 'BRASS LAMP', 'SILK BLOUSE',
              'GARDEN GNOME', 'WICKER CHAIR', 'TEA KETTLE', 'BOWLING BALL',
              'WALL CLOCK', 'CROCK POT', 'RECLINER', 'FLOOR RUG')

# Attack names shouted when a head lands a hit.
MOVES = ('MEWING UPPERCUT!', 'CANTHAL TILT CRUSH!', 'JAWLINE JAB!', 'HUNTER EYES HAYMAKER!',
         'BONE SMASH!', 'GONIAL ANGLE GUILLOTINE!', 'MAXILLA MISSILE!', 'ZYGO ZINGER!',
         'MOG BEAM!', 'LOOKSMAX LARIAT!', 'HALO EFFECT HOOK!', 'FOX EYE FLURRY!',
         'PSL PILEDRIVER!', 'TONGUE POSTURE TORNADO!', 'CHEEKBONE CHOP!',
         'MIDFACE MELTDOWN!', 'HEIGHTMOG HAMMER!', 'SIGMA STARE!', 'CHIN CHECK!',
         'FRAUDMAX FAKEOUT!', 'COPE CRUSHER!', 'BUCCAL FAT BLAST!', 'GUA SHA SLAP!',
         'THUMBPULL THRUST!', 'SKINCARE SUPLEX!', 'BROW RIDGE BASH!')
MOVE_LEN = 0.8   # seconds an attack name stays up
FIGHT_LEN = 0.45  # seconds FIGHT! is up before the fight starts
SPARK_LEN = 0.4   # seconds a hit spark lasts

# PSL tiers, low to high: (lower bound, label, rgb). Same cut-offs as
# director.psl_tier.
TIERS = (
    (0.0, 'SUBHUMAN', (0.55, 0.55, 0.60)),
    (1.5, 'SUB5', (0.70, 0.60, 0.85)),
    (2.5, 'LTN', (0.40, 0.75, 1.00)),
    (3.5, 'MTN', (0.30, 1.00, 0.50)),
    (4.5, 'HTN', (1.00, 0.95, 0.20)),
    (5.5, 'CHADLITE', (1.00, 0.55, 0.10)),
    (6.5, 'CHAD', (1.00, 0.15, 0.20)),
    (7.5, 'TERACHAD', (1.00, 0.30, 1.00)),
)

FACE_A_LEFT = (True, True, False, False)

# Text elements: name -> (w, h, font, size, style). All centre aligned. The
# fighter names use a cleaner, heavier face than the rest of the HUD and are
# sized big, to read like a fighting-game nameplate over each health bar.
TEXTS = {
    'title': (1180, 360, 'Impact', 250, 'title'),
    'center': (1100, 380, 'Impact', 270, 'center'),
    'sub': (1100, 120, 'Impact', 78, 'sub'),
    'name_a': (440, 116, 'Arial Black', 64, 'name'),
    'name_b': (440, 116, 'Arial Black', 64, 'name'),
    'psl_a': (240, 80, 'Impact', 46, 'psl'),
    'psl_b': (240, 80, 'Impact', 46, 'psl'),
    'clock': (190, 140, 'Impact', 96, 'clock'),
    'move': (1000, 150, 'Impact', 92, 'move'),
}
ORDER = ('title', 'center', 'sub', 'name_a', 'name_b', 'psl_a', 'psl_b',
         'clock', 'move')
# GLSL Multi TOP inputs of each face (keep this <= 11 or the text samplers garble).
FACE_INPUTS = ('title', 'center', 'sub', 'name_a', 'name_b', 'psl_a', 'psl_b',
               'clock', 'move')

# Styles: inner outline px, outer outline px, shadow px, fill top/mid/low/bottom,
# inner + outer outline colour, use text colour (tier) instead of gradient.
STYLES = {
    'title': dict(r1=9, r2=24, sh=14, c0=(1, 1, .75), c1=(1, .86, .05), c2=(1, .45, 0),
                  c3=(.85, .04, .02), o1=(.06, .02, .10), o2=(.08, .25, 1.0), tint=0),
    'center': dict(r1=8, r2=20, sh=12, c0=(1, 1, 1), c1=(1, .92, .3), c2=(1, .5, .05),
                   c3=(.9, .08, .05), o1=(.06, .02, .10), o2=(.95, .1, .12), tint=0),
    'sub': dict(r1=4, r2=10, sh=6, c0=(1, 1, 1), c1=(.86, .9, 1), c2=(.55, .62, .8),
                c3=(.9, .93, 1), o1=(.04, .02, .08), o2=(.1, .25, .95), tint=0),
    'name': dict(r1=4, r2=7, sh=4, c0=(1, 1, 1), c1=(.9, .92, 1), c2=(.6, .66, .82),
                 c3=(.95, .97, 1), o1=(.04, .02, .08), o2=(.04, .02, .08), tint=0),
    'psl': dict(r1=4, r2=7, sh=4, c0=(1, 1, .8), c1=(1, .9, .2), c2=(1, .6, .05),
                c3=(1, .8, .2), o1=(.04, .02, .08), o2=(.04, .02, .08), tint=0),
    'move': dict(r1=5, r2=11, sh=7, c0=(.85, 1, 1), c1=(.2, 1, .95), c2=(1, .2, .85),
                 c3=(.55, .05, .9), o1=(.04, .02, .08), o2=(1, 1, .3), tint=0, chrome=1),
    'clock': dict(r1=5, r2=9, sh=5, c0=(1, 1, .85), c1=(1, .9, .2), c2=(1, .55, .05),
                  c3=(.95, .2, .05), o1=(.04, .02, .08), o2=(.04, .02, .08), tint=0),
}

# Face layout (pixels, origin bottom-left). The scoreboard is a light overlay
# at the top edge; there is no solid panel, so the 3D scene (sky, canopy, crowd)
# shows through the whole face, up behind the bars and names.
BAR_Y0, BAR_Y1 = 1120, 1170
BAR_L = (120, 540)
BAR_R = (RES - 540, RES - 120)
NAME_Y = 1222        # nameplate centre, just above each bar
INFO_Y = 1090        # PSL number, under the outer end of each bar
SCRIM_Y = 1055       # soft top scrim fades in above this line (no solid panel)
NAME_SHEAR = 0.0     # nameplate slant (0 = horizontal)
CLOCK_C = (640, 1150)

STYLE_GLSL = r'''// generated by mogoff/hud.py: styled text (gradient fill, two outlines, shadow)
out vec4 fragColor;
const float R1 = {r1:.1f}, R2 = {r2:.1f}, SH = {sh:.1f};
const vec3 C0 = vec3({c0}), C1 = vec3({c1}), C2 = vec3({c2}), C3 = vec3({c3});
const vec3 O1 = vec3({o1}), O2 = vec3({o2});
const float TINT = {tint:.1f}, Y0 = {y0:.4f}, Y1 = {y1:.4f}, CHROME = {chrome:.1f}, BEV = {bev:.1f};
float m(vec2 uv) {{ return texture(sTD2DInputs[0], uv).a; }}
float soft(vec2 uv, vec2 px) {{
	float s = m(uv);
	for (int i = 0; i < 12; i++) {{
		float ang = 6.2831853 * float(i) / 12.0;
		vec2 d = vec2(cos(ang), sin(ang)) * BEV * px;
		s += m(uv + d * 0.5) + m(uv + d);
	}}
	return s / 25.0;
}}
vec3 chrome(vec2 uv, vec2 px, float g) {{
	// bevel normal from the blurred mask, lit from the top left
	vec2 e = vec2(BEV * 0.5, 0.0) * px, f = vec2(0.0, BEV * 0.5) * px;
	float gx = soft(uv + e, px) - soft(uv - e, px), gy = soft(uv + f, px) - soft(uv - f, px);
	vec3 n = normalize(vec3(-gx, -gy, 0.35));
	vec3 L = normalize(vec3(-0.5, 0.7, 0.6));
	float dif = max(dot(n, L), 0.0);
	float spec = pow(max(reflect(-L, n).z, 0.0), 24.0);
	// sky above a hard horizon, dark ground below fading to warm light
	vec3 env = g > 0.5 ? mix(vec3(0.88, 0.95, 1.0), vec3(0.18, 0.32, 0.85), (g - 0.5) * 2.0)
	                   : mix(vec3(1.0, 0.82, 0.55), vec3(0.22, 0.10, 0.18), g * 2.0);
	env += smoothstep(0.035, 0.0, abs(g - 0.5)) * 0.6;
	return env * (0.55 + 0.6 * dif) + vec3(spec);
}}
float dil(vec2 uv, float r, vec2 px) {{
	float a = m(uv);
	for (int k = 1; k <= 3; k++) {{
		float rr = r * float(k) / 3.0;
		for (int i = 0; i < 16; i++) {{
			float ang = 6.2831853 * (float(i) + 0.5 * float(k)) / 16.0;
			a = max(a, m(uv + vec2(cos(ang), sin(ang)) * rr * px));
		}}
	}}
	return a;
}}
void main() {{
	vec2 uv = vUV.st;
	vec2 px = uTD2DInfos[0].res.xy;
	vec4 src = texture(sTD2DInputs[0], uv);
	float a = src.a;
	float a1 = dil(uv, R1, px);
	float a2 = dil(uv, R2, px);
	float sh = dil(uv + vec2(-SH, SH) * px, R2, px) * 0.75;
	float g = clamp((uv.y - Y0) / max(Y1 - Y0, 1e-3), 0.0, 1.0);
	vec3 fill = g > 0.5 ? mix(C1, C0, (g - 0.5) * 2.0) : mix(C3, C2, g * 2.0);
	fill += smoothstep(0.03, 0.0, abs(g - 0.82)) * 0.35;
	vec3 tint = src.rgb / max(a, 1e-4);
	fill = mix(fill, tint * (0.65 + 0.55 * g) + smoothstep(0.04, 0.0, abs(g - 0.8)) * 0.4, TINT);
	if (CHROME > 0.5 && a > 0.0) fill = chrome(uv, px, g);
	vec3 o2 = mix(O2, tint, TINT * 0.0);
	vec4 c = vec4(0.0, 0.0, 0.0, sh);
	c = vec4(o2, 1.0) * a2 + c * (1.0 - a2);
	c = vec4(O1, 1.0) * a1 + c * (1.0 - a1);
	c = vec4(clamp(fill, 0.0, 1.0), 1.0) * a + c * (1.0 - a);
	fragColor = TDOutputSwizzle(c);
}}
'''

FACE_GLSL = r'''// generated by mogoff/hud.py: one cube face of the HUD
// inputs: 0 title 1 center 2 sub 3 name_a 4 name_b 5 psl_a 6 psl_b 7 clock 8 move
uniform vec4 uBars;   // A value, B value, A trail, B trail (0..1)
uniform vec4 uAnim;   // time, title alpha, title scale, center alpha
uniform vec4 uAnim2;  // center scale, sub alpha, hud alpha, flash
uniform vec4 uMisc;   // A on left (1/0), winner (0/1/2), shake x, shake y
uniform vec4 uTier;   // A tier rgb.. packed: A tier index, B tier index, result t, low pulse
uniform vec4 uMove;   // attack name: alpha, scale, attacker is A (1/0), tilt (radians)
uniform vec4 uSpark;  // hit spark: x, y (px), age 0..1, power (0 = none)
out vec4 fragColor;
const vec2 BL = vec2({bl0:.1f}, {bl1:.1f}), BR = vec2({br0:.1f}, {br1:.1f});
const float BY0 = {by0:.1f}, BY1 = {by1:.1f}, NAMEY = {namey:.1f}, INFOY = {infoy:.1f};
const float SCRIMY = {scrimy:.1f}, NAMESHEAR = {nameshear:.3f};
const vec2 CLOCKC = vec2({cx:.1f}, {cy:.1f});
const float PSLMAX = {pslmax:.1f};

void over(inout vec4 d, vec4 s) {{ d = s + d * (1.0 - s.a); }}
vec4 place(sampler2D s, vec2 p, vec2 c, float scale) {{
	vec2 size = vec2(textureSize(s, 0)) * scale;
	vec2 uv = (p - c) / size + 0.5;
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return vec4(0.0);
	return texture(s, uv);
}}
// Nameplate: centred at c with a slight italic shear for a fighting-game look.
vec4 placeName(sampler2D s, vec2 p, vec2 c, float scale) {{
	vec2 size = vec2(textureSize(s, 0)) * scale;
	vec2 q = p - c;
	q.y -= NAMESHEAR * q.x;
	vec2 uv = q / size + 0.5;
	if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) return vec4(0.0);
	return texture(s, uv);
}}
// One PSL bar; drains towards its outer edge (left bar to the left).
vec4 bar(vec2 p, vec2 xr, bool leftSide, float v, float trail, float glow, float hurt) {{
	float bw = 7.0, fr = 5.0;
	vec2 lo = vec2(xr.x, BY0), hi = vec2(xr.y, BY1);
	if (p.x < lo.x - bw - fr || p.x > hi.x + bw + fr || p.y < lo.y - bw - fr || p.y > hi.y + bw + fr)
		return vec4(0.0);
	vec4 c = vec4(0.0);
	float w = hi.x - lo.x;
	float u = (p.x - lo.x) / w;
	float f = leftSide ? 1.0 - u : u;          // 0 at outer edge
	float fy = (p.y - lo.y) / (hi.y - lo.y);
	bool inside = p.x >= lo.x && p.x <= hi.x && p.y >= lo.y && p.y <= hi.y;
	bool inFrame = p.x >= lo.x - fr && p.x <= hi.x + fr && p.y >= lo.y - fr && p.y <= hi.y + fr;
	if (!inFrame) return vec4(0.02, 0.01, 0.05, 1.0);   // black border
	if (!inside) {{
		float t = clamp((p.y - lo.y + fr) / (hi.y - lo.y + 2.0 * fr), 0.0, 1.0);
		vec3 chrome = mix(vec3(0.35, 0.36, 0.45), vec3(0.95, 0.96, 1.0), smoothstep(0.2, 0.8, t));
		return vec4(mix(chrome, vec3(1.0, 0.85, 0.3), glow), 1.0);
	}}
	vec3 bg = mix(vec3(0.18, 0.0, 0.03), vec3(0.32, 0.02, 0.06), fy);
	c = vec4(bg, 1.0);
	if (f < trail) c.rgb = mix(vec3(0.85, 0.05, 0.05), vec3(1.0, 0.45, 0.35), fy);
	if (f < v) {{
		vec3 top = vec3(1.0, 1.0, 0.7), mid = vec3(1.0, 0.85, 0.05), bot = vec3(1.0, 0.45, 0.0);
		vec3 fill = fy > 0.55 ? mix(mid, top, (fy - 0.55) / 0.45) : mix(bot, mid, fy / 0.55);
		fill = mix(fill, vec3(1.0), smoothstep(0.06, 0.0, abs(fy - 0.78)) * 0.5);
		fill = mix(fill, vec3(1.0, 0.2, 0.15), hurt);
		c.rgb = fill;
	}}
	float seg = f * PSLMAX;
	float tick = abs(fract(seg + 0.5) - 0.5) * w / PSLMAX;
	if (tick < 1.5 && seg > 0.5 && seg < PSLMAX - 0.5) c.rgb *= 0.55;
	return c;
}}
void main() {{
	vec2 p = vUV.st * vec2({res:.1f});
	p += uMisc.zw;
	bool aLeft = uMisc.x > 0.5;
	float hud = uAnim2.z;
	vec4 c = vec4(0.0);
	float t = uAnim.x;
	float pulse = 0.5 + 0.5 * sin(t * 18.0);
	if (hud > 0.001) {{
		float win = uMisc.y;
		float aGlow = (win == 1.0 ? pulse : 0.0), bGlow = (win == 2.0 ? pulse : 0.0);
		float aHurt = (win == 2.0 ? pulse * 0.8 : uTier.w * step(uBars.x, 0.25) * pulse * 0.6);
		float bHurt = (win == 1.0 ? pulse * 0.8 : uTier.w * step(uBars.y, 0.25) * pulse * 0.6);
		vec2 xa = aLeft ? BL : BR, xb = aLeft ? BR : BL;
		vec4 h = vec4(0.0);
		// soft overlay scrim instead of a solid panel: the 3D scene shows
		// through, darkened just a touch toward the very top for legibility
		float scrim = smoothstep(SCRIMY, {res:.1f}, p.y) * 0.34;
		over(h, vec4(0.015, 0.01, 0.05, scrim));
		over(h, bar(p, xa, aLeft, uBars.x, uBars.z, aGlow, aHurt));
		over(h, bar(p, xb, !aLeft, uBars.y, uBars.w, bGlow, bHurt));
		float ca = (xa.x + xa.y) * 0.5, cb = (xb.x + xb.y) * 0.5;
		over(h, placeName(sTD2DInputs[3], p, vec2(ca, NAMEY), 1.0));
		over(h, placeName(sTD2DInputs[4], p, vec2(cb, NAMEY), 1.0));
		float qa = (xa.y - xa.x) * 0.31, qb = (xb.y - xb.x) * 0.31;
		float oa = aLeft ? -qa : qa, ob = aLeft ? qb : -qb;   // PSL number at outer side
		over(h, place(sTD2DInputs[5], p, vec2(ca + oa, INFOY), 1.0));
		over(h, place(sTD2DInputs[6], p, vec2(cb + ob, INFOY), 1.0));
		over(h, place(sTD2DInputs[7], p, CLOCKC, 1.0));
		c = h * hud;
	}}
	if (uMove.x > 0.001) {{
		// attack name slams in on the attacker's side, tilted like a 90s callout
		float side = ((uMove.z > 0.5) == aLeft) ? -1.0 : 1.0;
		vec2 mc = vec2(640.0 + side * 110.0, 745.0);
		float ca = cos(uMove.w * side), sa = sin(uMove.w * side);
		vec2 q = mat2(ca, sa, -sa, ca) * (p - mc) + mc;
		over(c, place(sTD2DInputs[8], q, mc, uMove.y) * uMove.x);
	}}
	if (uAnim2.y > 0.001) over(c, place(sTD2DInputs[2], p, vec2(640.0, 420.0), 1.0) * uAnim2.y);
	if (uAnim.w > 0.001) over(c, place(sTD2DInputs[1], p, vec2(640.0, 640.0), uAnim2.x) * uAnim.w);
	if (uAnim.y > 0.001) {{
		vec4 tt = place(sTD2DInputs[0], p, vec2(640.0, 660.0), uAnim.z);
		// chrome glint sweeping across the title
		float sweep = fract(t * 0.45) * 2600.0 - 700.0;
		float g = smoothstep(60.0, 0.0, abs((p.x + (p.y - 640.0) * 0.6) - sweep));
		tt.rgb += g * tt.a * 0.6;
		over(c, tt * uAnim.y);
	}}
	if (uSpark.w > 0.001) {{
		// pixel-art impact star at the projected hit point
		vec2 d = floor(p / 4.0) * 4.0 - uSpark.xy;
		float r = length(d), a = atan(d.y, d.x), age = uSpark.z;
		float R = mix(110.0, 300.0, sqrt(age)) * uSpark.w;
		float rays = pow(abs(cos(a * 4.0 + 0.4)), 16.0) + 0.6 * pow(abs(cos(a * 6.0 + 1.3)), 24.0);
		float star = smoothstep(R, R * 0.6, r / (0.3 + 0.7 * rays));
		float ring = smoothstep(10.0, 0.0, abs(r - R * 1.15)) * (1.0 - age);
		float core = smoothstep(R * 0.4, R * 0.1, r);
		float al = clamp(star + ring, 0.0, 1.0) * (1.0 - age * age);
		vec3 col = mix(vec3(1.0, 0.45, 0.05), vec3(1.0, 1.0, 0.8), max(core, ring));
		over(c, vec4(col, 1.0) * al);
	}}
	if (uAnim2.w > 0.001) {{
		float r = length(p - vec2(640.0)) / 640.0;
		over(c, vec4(1.0, 1.0, 0.92, 1.0) * uAnim2.w * smoothstep(1.0, 0.6, r));
	}}
	fragColor = TDOutputSwizzle(clamp(c, 0.0, 1.0));
}}
'''

UPDATE_TEXT = '''import mogoff.hud
def onFrameStart(frame):
\tmogoff.hud.update(me.parent())
'''


def _v3(c):
    return '{:.3f}, {:.3f}, {:.3f}'.format(*c)


def tier_of(psl):
    idx = 0
    for i, (lo, _, _) in enumerate(TIERS):
        if psl >= lo:
            idx = i
    return idx


def build(comp, ctx):
    root = ctx['root']
    for i, name in enumerate(ORDER):
        w, h, font, size, style = TEXTS[name]
        y = -i * 120
        t = create(comp, 'textTOP', 'txt_' + name, 0, y,
                   outputresolution='custom', resolutionw=w, resolutionh=h,
                   text='', font=font, fontsizex=size, alignx='center', aligny='center',
                   fontcolorr=1, fontcolorg=1, fontcolorb=1, fontalpha=1, bgalpha=0,
                   fontautosize='fitiffat', borderspace1=24, borderspace2=8)
        st = STYLES[style]
        half = 0.37 * size / h
        code = STYLE_GLSL.format(
            r1=st['r1'], r2=st['r2'], sh=st['sh'], c0=_v3(st['c0']), c1=_v3(st['c1']),
            c2=_v3(st['c2']), c3=_v3(st['c3']), o1=_v3(st['o1']), o2=_v3(st['o2']),
            tint=st['tint'], y0=0.5 - half, y1=0.5 + half,
            chrome=st.get('chrome', 0), bev=max(4.0, 0.09 * size))
        d = create(comp, 'textDAT', 'sty_{}_frag'.format(name), 150, y)
        d.text = code
        g = create(comp, 'glslTOP', 'sty_' + name, 300, y, pixeldat=d.path,
                   outputresolution='custom', resolutionw=w, resolutionh=h,
                   format='rgba8fixed')
        wire(t, g)

    fd = create(comp, 'textDAT', 'face_frag', 500, 200)
    fd.text = FACE_GLSL.format(
        bl0=BAR_L[0], bl1=BAR_L[1], br0=BAR_R[0], br1=BAR_R[1], by0=BAR_Y0, by1=BAR_Y1,
        namey=NAME_Y, infoy=INFO_Y, scrimy=SCRIM_Y, nameshear=NAME_SHEAR,
        cx=CLOCK_C[0], cy=CLOCK_C[1], pslmax=PSL_MAX, res=RES)
    for k in range(1, 5):
        y = -(k - 1) * 200
        g = create(comp, 'glslmultiTOP', 'face{}'.format(k), 600, y, pixeldat=fd.path,
                   outputresolution='custom', resolutionw=RES, resolutionh=RES,
                   format='rgba8fixed')
        _set_uniform_names(g)
        for name in FACE_INPUTS:
            src = comp.op('sty_' + name)
            src.outputConnectors[0].connect(g)
        lab = create(comp, 'textTOP', 'label{}'.format(k), 750, y - 80,
                     outputresolution='custom', resolutionw=RES, resolutionh=RES,
                     text='SIDE {}'.format(k), font='Arial Black', fontsizex=36,
                     alignx='left', aligny='bottom', positionx=40, positiony=40,
                     fontcolorr=1, fontcolorg=1, fontcolorb=1, bgalpha=0)
        setp(lab, fontalpha=Expr("0.6 if op('{}').par.Guides else 0".format(root)))
        ov = create(comp, 'overTOP', 'over{}'.format(k), 750, y,
                    outputresolution='custom', resolutionw=RES, resolutionh=RES)
        wire(lab, ov, 0)
        wire(g, ov, 1)
        n = create(comp, 'nullTOP', 'out{}'.format(k), 900, y)
        wire(ov, n)

    ex = create(comp, 'executeDAT', 'hud_update', 0, 200)
    ex.text = UPDATE_TEXT
    ex.par.framestart = True
    ex.par.active = True
    update(comp)


def _set_uniform_names(g):
    names = ('uBars', 'uAnim', 'uAnim2', 'uMisc', 'uTier', 'uMove', 'uSpark')
    try:
        g.seq.vec.numBlocks = max(g.seq.vec.numBlocks, len(names))
    except Exception as e:  # noqa: BLE001
        log('WARN hud vec seq', e)
    for i, n in enumerate(names):
        setp(g, **{'vec{}name'.format(i): n})


def _set_vec(g, i, vals):
    p = g.par
    for axis, v in zip('xyzw', vals):
        setattr(p, 'vec{}value{}'.format(i, axis), v)


# ---------------------------------------------------------------- state

_mem = {}


def _demo_state(comp):
    """Stand-in fight loop used while director/state does not exist."""
    root = comp.parent()
    seed = int(root.par.Seed.eval()) if hasattr(root.par, 'Seed') else 0
    t = td.absTime.seconds
    loop = sum(DEMO_DUR.values())
    rnd_i = int(t // loop)
    lt = t - rnd_i * loop
    rnd = random.Random(seed * 1000 + rnd_i)
    names = rnd.sample(DEMO_NAMES, 2)
    winner = rnd.choice((1, 2))
    base_a, base_b = rnd.uniform(2.0, 4.5), rnd.uniform(2.0, 4.5)
    phase, phase_t = INTRO, lt
    for ph in (INTRO, FIGHT, RESULT, COUNTDOWN):
        if phase_t < DEMO_DUR[ph]:
            phase = ph
            break
        phase_t -= DEMO_DUR[ph]
    fight_t = min(max(lt - DEMO_DUR[INTRO], 0.0), DEMO_DUR[FIGHT])
    k = fight_t / DEMO_DUR[FIGHT]

    def psl(base, mine, ph):
        wob = 0.6 * math.sin(fight_t * 0.9 + ph) + 0.3 * math.sin(fight_t * 2.3 + ph * 2)
        end = 7.6 if mine else 1.2
        return max(0.0, min(PSL_MAX, base + (end - base) * k ** 1.5 + wob * (1 - k)))

    return {
        'phase': phase, 'phase_t': phase_t,
        'clock': DEMO_DUR[FIGHT] - fight_t,
        'countdown': DEMO_DUR[COUNTDOWN] - phase_t if phase == COUNTDOWN else DEMO_DUR[COUNTDOWN],
        'a_psl': psl(base_a, winner == 1, 0.0), 'b_psl': psl(base_b, winner == 2, 1.7),
        'a_hp': 1.0 - (0.2 if winner == 1 else 0.9) * k, 'b_hp': 1.0 - (0.2 if winner == 2 else 0.9) * k,
        'winner': winner if phase >= RESULT else 0,
        'round': rnd_i + 1, 'streak': 0,
        'a_hit': 1.0 if phase == FIGHT and fight_t % 4.6 < 0.1 else 0.0,
        'b_hit': 1.0 if phase == FIGHT and (fight_t + 2.3) % 4.6 < 0.1 else 0.0,
        'name_a': names[0], 'name_b': names[1], 'subt_a': '', 'subt_b': '',
    }


def read_state(comp):
    """Director state (docs/ARCHITECTURE.md, "Fight state") in HUD terms."""
    root = comp.parent()
    src = root.op('director/state')
    if src is None or not src.isCHOP or src.chan('phase_id') is None:
        return _demo_state(comp)

    def ch(name, default=0.0):
        c = src.chan(name)
        return c.eval() if c is not None else default

    phase = int(round(ch('phase_id', FIGHT)))
    win = int(round(ch('winner', -1)))
    s = {'phase': phase, 'phase_t': ch('phase_time'),
         'phase_len': ch('phase_time') + ch('phase_left'),
         'clock': ch('round_left', 60.0),
         'countdown': ch('phase_left') if phase == COUNTDOWN else 0.0,
         'a_psl': ch('a_psl', 4.0), 'b_psl': ch('b_psl', 4.0),
         'a_hp': ch('a_hp', ch('a_psl', 4.0) / PSL_MAX),
         'b_hp': ch('b_hp', ch('b_psl', 4.0) / PSL_MAX),
         'a_hit': ch('a_hit'), 'b_hit': ch('b_hit'),
         'winner': win + 1 if win >= 0 else 0,
         'round': ch('round', 1), 'remaining': ch('remaining', 2),
         'name_a': 'FIGHTER A', 'name_b': 'FIGHTER B', 'subt_a': '', 'subt_b': ''}
    table = root.op('director/state_table')
    if table is not None and table.isDAT:
        for who in ('a', 'b'):
            cell = table[who + '_short', 1]
            if cell is None or not cell.val:
                cell = table[who + '_name', 1]
            if cell is not None and cell.val:
                s['name_' + who] = cell.val.replace('_', ' ').replace('-', ' ')
            cell = table[who + '_subtitle', 1]
            s['subt_' + who] = cell.val if cell is not None else ''
    return s


# ---------------------------------------------------------------- update

def _ease_out_back(x):
    x = min(max(x, 0.0), 1.0)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _slam(t, dur=0.28, start=2.6):
    """Scale for a text slamming in: start -> 1 over dur seconds."""
    return start + (1.0 - start) * _ease_out_back(t / dur)


def _set_text(comp, name, text):
    if _mem.get(name) == text:
        return
    o = comp.op('txt_' + name)
    if o is not None:
        o.par.text = text
        _mem[name] = text


def _fit_move(comp, name):
    """Shrink the font so the callout fits its texture, and return the largest
    slam scale that keeps it on screen (it sits 110 px off centre)."""
    o = comp.op('txt_move')
    w0, size = TEXTS['move'][0], TEXTS['move'][3]
    try:
        o.par.fontsizex = size
        w = o.evalTextSize(name)[0]
        if w > w0 - 60:
            o.par.fontsizex = size * (w0 - 60) / w
            w = w0 - 60
    except Exception:  # noqa: BLE001
        w = w0
    return 2.0 * (640.0 - 110.0 - 24.0) / (w + 40.0)


def _attack_name(comp, s, phase, t):
    """Shout a random looksmaxxing move each time a head lands a hit
    (rising edge of director a_hit / b_hit). Returns the uMove uniform."""
    for who, key in ((1.0, 'a_hit'), (0.0, 'b_hit')):
        v = s.get(key, 0.0)
        if phase == FIGHT and v > 0.8 and _mem.get('prev_' + key, 0.0) <= 0.8:
            last = _mem.get('move_text')
            name = random.choice([m for m in MOVES if m != last])
            _set_text(comp, 'move', name)
            _mem.update(move_text=name, move_t0=t, move_who=who,
                        move_tilt=random.uniform(0.06, 0.14),
                        move_fit=_fit_move(comp, name))
        _mem['prev_' + key] = v
    lt = t - _mem.get('move_t0', -99.0)
    if lt > MOVE_LEN or phase not in (FIGHT, RESULT):
        return 0.0, 1.0, _mem.get('move_who', 1.0), 0.0
    alpha = 1.0 if lt < MOVE_LEN - 0.25 else max(0.0, (MOVE_LEN - lt) / 0.25)
    scale = min(_slam(lt, 0.16, 2.0) * (1.0 + 0.04 * lt), _mem.get('move_fit', 1.0))
    return alpha, scale, _mem['move_who'], _mem['move_tilt']


def _impact(comp, s, phase, t):
    """On each landed hit (rising a_hit / b_hit) remember a world-space point
    between the heads, nearer the defender. Returns (point, age 0..1) or None."""
    f = comp.parent().op('director/fighters')
    for att, key in ((0, 'a_hit'), (1, 'b_hit')):
        v = s.get(key, 0.0)
        if phase == FIGHT and v > 0.8 and _mem.get('imp_' + key, 0.0) <= 0.8 and f is not None:
            pa = [f[c].eval() if f.chan(c) is not None else 0.0 for c in ('a_tx', 'a_tz')]
            pb = [f[c].eval() if f.chan(c) is not None else 0.0 for c in ('b_tx', 'b_tz')]
            src, dst = (pa, pb) if att == 0 else (pb, pa)
            k = 0.62
            _mem['imp_p'] = (src[0] + (dst[0] - src[0]) * k,
                             C.CAM_Y + random.uniform(-0.25, 0.35),
                             src[1] + (dst[1] - src[1]) * k)
            _mem['imp_t0'] = t
        _mem['imp_' + key] = v
    age = (t - _mem.get('imp_t0', -99.0)) / SPARK_LEN
    if age >= 1.0 or 'imp_p' not in _mem:
        return None
    return _mem['imp_p'], max(0.0, age)


def _project(i, pt):
    """World point -> (x, y) pixels on cube face i (0-based); None if behind."""
    tx, ty, tz, yaw, fov, _ = face_transform(i)
    a = math.radians(yaw)
    rx, ry, rz = pt[0] - tx, pt[1] - ty, pt[2] - tz
    depth = -(rx * math.sin(a) + rz * math.cos(a))
    if depth < 0.1:
        return None
    side = rx * math.cos(a) - rz * math.sin(a)
    h = math.tan(math.radians(fov) / 2.0) * depth
    return (0.5 + 0.5 * side / h) * RES, (0.5 + 0.5 * ry / h) * RES


def _shake_cameras(comp, sx, sy):
    """Screen shake for the 3D scene: nudge each cube camera by the HUD's offset."""
    rig = comp.parent().op('rig')
    if rig is None:
        return
    for i in range(4):
        cam = rig.op('cam{}'.format(i + 1))
        if cam is None:
            continue
        yaw, fov = face_transform(i)[3], face_transform(i)[4]
        deg = fov / RES
        cam.par.ry = yaw + sx * deg
        cam.par.rx = -sy * deg
    from . import film
    film.set_shake(sx, sy)


def update(comp):
    s = read_state(comp)
    t = td.absTime.seconds
    dt = 1.0 / max(td.project.cookRate, 1.0)
    phase, pt = s['phase'], s['phase_t']

    va = min(max(s['a_hp'], 0.0), 1.0)
    vb = min(max(s['b_hp'], 0.0), 1.0)
    ta, tb = _mem.get('trail_a', va), _mem.get('trail_b', vb)
    rate = 0.25 * dt
    ta = va if va > ta else max(va, ta - rate)
    tb = vb if vb > tb else max(vb, tb - rate)
    if phase == INTRO and pt < 0.1:
        ta, tb = va, vb
    _mem['trail_a'], _mem['trail_b'] = ta, tb

    for who in ('a', 'b'):
        _set_text(comp, 'name_' + who, s['name_' + who].upper())
        _set_text(comp, 'psl_' + who, 'PSL {:.1f}'.format(s[who + '_psl']))
    _set_text(comp, 'clock', '{:02d}'.format(int(math.ceil(max(s['clock'], 0.0)))))

    move_a, move_s, move_who, move_tilt = _attack_name(comp, s, phase, t)

    title_a, title_s, center_a, center_s, sub_a, hud_a, flash = 0, 1, 0, 1, 0, 0, 0
    shake = 0.0
    winner = s['winner']
    wname = s['name_a'] if winner == 1 else s['name_b']
    lname = s['name_b'] if winner == 1 else s['name_a']
    intro_len = s.get('phase_len') or DEMO_DUR[INTRO]
    if phase == INTRO:
        title_a = 1.0 if pt < intro_len - FIGHT_LEN else max(0.0, 1.0 - (pt - (intro_len - FIGHT_LEN)) * 12)
        title_s = _slam(pt)
        shake = max(0.0, 1.0 - pt / 0.5) * 14
        if pt < intro_len - FIGHT_LEN:
            sub_a = min(1.0, max(0.0, (pt - 0.4) * 4))
            _set_text(comp, 'sub', 'ROUND {}   {} VS {}'.format(
                int(s['round']), s['name_a'].upper(), s['name_b'].upper()))
        else:
            ft = pt - (intro_len - FIGHT_LEN)
            _set_text(comp, 'center', 'FIGHT!')
            center_a, center_s = 1.0, _slam(ft, 0.12, 2.6)
            shake = max(shake, max(0.0, 1.0 - ft / 0.4) * 10)
        hud_a = min(1.0, pt / 1.0)
    elif phase == FIGHT:
        hud_a = 1.0
        if pt < 0.2:   # FIGHT! punches out past the camera
            _set_text(comp, 'center', 'FIGHT!')
            center_a, center_s = max(0.0, 1.0 - pt / 0.2), 1.0 + pt * 5.0
    elif phase == RESULT:
        hud_a = 1.0
        _set_text(comp, 'center', 'MOGGED!')
        center_a, center_s = 1.0, _slam(pt, 0.25, 3.0)
        flash = max(0.0, 0.7 - pt * 2.0)
        shake = max(0.0, 1.0 - pt / 0.6) * 18
        if pt > 0.7:
            sub_a = min(1.0, (pt - 0.7) * 4)
            _set_text(comp, 'sub', '{} MOGS {}'.format(wname.upper(), lname.upper()))
    elif phase == IMPLODE:
        hud_a = max(0.0, 1.0 - pt * 2.0)
        champ = s['name_a'] if s['a_psl'] >= s['b_psl'] else s['name_b']
        _set_text(comp, 'center', 'K.O.')
        center_a, center_s = min(1.0, pt * 3), _slam(pt, 0.25, 3.0)
        shake = max(0.0, 1.0 - pt / 0.6) * 18
        sub_a = 1.0
        _set_text(comp, 'sub', '{} MOGGED THEM ALL'.format(champ.upper()))
    elif phase == COUNTDOWN:
        hud_a = max(0.0, 1.0 - pt * 2.0)
        n = int(math.ceil(max(s['countdown'], 0.0)))
        frac = s['countdown'] - math.floor(s['countdown'])
        if n > 0:
            _set_text(comp, 'center', str(n))
            local = 1.0 - frac if frac > 0 else 0.0
            center_a = 1.0 if local < 0.75 else max(0.0, 1.0 - (local - 0.75) * 4)
            center_s = _slam(local, 0.2, 1.8)
        title_a, title_s = 0.0, 1.0
        sub_a = 1.0
        _set_text(comp, 'sub', 'NEXT CHALLENGER FOR {}'.format(wname.upper()))

    imp = _impact(comp, s, phase, t)
    if imp is not None:
        age = imp[1]
        shake = max(shake, max(0.0, 1.0 - age * SPARK_LEN / 0.25) * 18)
        flash = max(flash, max(0.0, 0.3 - age * SPARK_LEN * 4.0))

    rnd = random.Random(int(t * 60))
    sx, sy = (rnd.random() - 0.5) * shake, (rnd.random() - 0.5) * shake
    from . import film
    film_on = film.active(comp.parent())
    low = 1.0 if phase == FIGHT else 0.0
    for k in range(1, 5):
        g = comp.op('face{}'.format(k))
        if g is None:
            continue
        _set_vec(g, 0, (va, vb, ta, tb))
        _set_vec(g, 1, (t, title_a, title_s, center_a))
        _set_vec(g, 2, (center_s, sub_a, hud_a, flash))
        _set_vec(g, 3, (1.0 if FACE_A_LEFT[k - 1] else 0.0, winner if phase in (RESULT, COUNTDOWN) else 0, sx, sy))
        _set_vec(g, 4, (tier_of(s['a_psl']), tier_of(s['b_psl']), pt, low))
        _set_vec(g, 5, (move_a, move_s, move_who, move_tilt))
        xy = _project(k - 1, imp[0]) if imp is not None else None
        if k == 1 and imp is not None and film_on:
            xy = film.hud_point(imp[0])   # face 1 is the film's HUD
        _set_vec(g, 6, (xy[0], xy[1], imp[1], 1.0) if xy else (0.0, 0.0, 0.0, 0.0))
    _shake_cameras(comp, sx, sy)
