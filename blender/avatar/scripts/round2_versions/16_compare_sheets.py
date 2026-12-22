"""Step 16 (system Python). Side-by-side sheets, round 2: real photo | round 1 | round 2 (Blender renders). Written to review/round2."""
from PIL import Image, ImageDraw, ImageFont
R = r"C:\Users\alexm\projects\ALEMORALV\blender\avatar"; O = R + r"\review\round2"; H = 900
F = ImageFont.truetype("arial.ttf", 24)
def get(p, box, lab):
    i = Image.open(R + "\\" + p).convert("RGB"); i = i.crop([int(b * s) for b, s in zip(box, (i.width, i.height) * 2)]); i = i.resize((int(i.width * H / i.height), H), Image.LANCZOS); d = ImageDraw.Draw(i); d.rectangle((0, 0, d.textlength(lab, F) + 16, 34), fill=(0, 0, 0)); d.text((8, 4), lab, fill="white", font=F); return i
def sheet(name, items):
    L = [get(*x) for x in items]; s = Image.new("RGB", (sum(i.width for i in L) + 8 * (len(L) - 1), H), "white"); x = 0
    for i in L: s.paste(i, (x, 0)); x += i.width + 8
    s.save(O + "\\" + name, quality=93); print(name, s.size)
r = lambda v: rf"review\round1\round1_{v}.png"; b = lambda v: rf"review\round2\round2_{v}.png"; ref = lambda v: rf"src\refs\{v}.jpg"
hf = (.26, .15, .76, .85); A, B = "round 1", "round 2"
sheet("compare_1_front.jpg", [(ref("ref_a_neutral_indoor"), (.25, .02, .72, .46), "real photo a"), (r("head_front"), hf, A), (b("head_front"), hf, B)])
sheet("compare_2_selfie.jpg", [(ref("ref_c_selfie_sun"), (.10, .0, .90, .80), "real photo c"), (r("head_selfie"), (.14, .06, .88, .84), A), (b("head_selfie"), (.14, .06, .88, .84), B)])
sheet("compare_3_threequarter.jpg", [(ref("ref_e_selfie_overcast"), (.0, .0, .72, .74), "real photo e"), (r("head_tq_right"), (.16, .12, .86, .86), A), (b("head_tq_right"), (.16, .12, .86, .86), B), (r("head_tq_left"), (.14, .12, .84, .86), A), (b("head_tq_left"), (.14, .12, .84, .86), B)])
sheet("compare_4_side.jpg", [(ref("ref_g_seated_side"), (.18, .0, .62, .42), "real photo g"), (r("head_side"), (.10, .12, .90, .90), A), (b("head_side"), (.10, .12, .90, .90), B), (r("head_back"), (.10, .12, .90, .90), A), (b("head_back"), (.10, .12, .90, .90), B)])
sheet("compare_5_body.jpg", [(ref("ref_f_fullbody"), (.0, .0, 1, 1), "real photo f"), (r("body_front"), (.12, 0, .88, 1), A), (b("body_front"), (.12, 0, .88, 1), B), (r("body_side"), (.15, 0, .85, 1), A), (b("body_side"), (.15, 0, .85, 1), B), (b("body_back"), (.15, 0, .85, 1), B)])
sheet("compare_6_idle.jpg", [(rf"review\round2\round2_idle{f:03d}_{v}.png", (.15, 0, .85, 1), f"round 2, Idle {f}") for f in (0, 90, 160) for v in ("body_front", "body_side")])
