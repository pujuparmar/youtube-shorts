"""Chand gayab: Hindi female voice + Blender 3D -> output/short.mp4
Test: python make_video.py --preview   (ek-ek still frame, voice vagar)"""
import asyncio, math, random, subprocess, sys
from pathlib import Path
import bpy
from mathutils import Vector

VOICE, RATE, FPS = "hi-IN-SwaraNeural", "+8%", 15
PREVIEW = "--preview" in sys.argv
OUT = Path("output"); FR = OUT / "frames"
FR.mkdir(parents=True, exist_ok=True)

LINES = [
    "सोचिए, आज रात आप ऊपर देखें, और चाँद गायब हो!",
    "सबसे पहले, रातें पहले से कहीं ज़्यादा अंधेरी हो जाएँगी।",
    "समुद्र का ज्वार-भाटा काफ़ी कमज़ोर पड़ जाएगा, क्योंकि फिर मुख्य रूप से सूरज का खिंचाव बचेगा।",
    "कई समुद्री और रात में जागने वाले जीवों की ज़िंदगी बिगड़ सकती है।",
    "और लाखों साल में धरती का झुकाव डगमगा सकता है, जिससे मौसम बदल सकते हैं। क्या आप चाँद को मिस करेंगे?",
]

# ---------- voice ----------
def duration(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                 "format=duration", "-of", "csv=p=0", str(p)]))

async def speak():
    import edge_tts
    for i, text in enumerate(LINES):
        await edge_tts.Communicate(text, VOICE, rate=RATE).save(str(OUT / f"v{i}.mp3"))

# ---------- 3D helpers ----------
def mat(color, rough=0.8, glow=0.0):
    m = bpy.data.materials.new("m"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if glow:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow
    return m

def noisy(c1, c2, scale, split=0.5):
    m = mat(c1); t = m.node_tree
    n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 6
    r = t.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color = split - 0.02, (*c1, 1)
    e[1].position, e[1].color = split + 0.02, (*c2, 1)
    tc = t.nodes.new("ShaderNodeTexCoord")
    t.links.new(tc.outputs["Object"], n.inputs["Vector"])
    t.links.new(n.outputs["Fac"], r.inputs["Fac"])
    t.links.new(r.outputs["Color"], t.nodes["Principled BSDF"].inputs["Base Color"])
    return m

def sphere(loc, r, m, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=r, location=loc)
    o = bpy.context.object; o.scale = scale
    bpy.ops.object.shade_smooth(); o.data.materials.append(m)
    return o

def earth(loc=(0, 0, 0), r=1.6):
    return sphere(loc, r, noisy((0.01, 0.09, 0.35), (0.07, 0.25, 0.05), 1.4, 0.52))

def moon(loc, r):
    return sphere(loc, r, noisy((0.22, 0.22, 0.22), (0.55, 0.55, 0.52), 4))

def reset(sun_energy, sun_rot, cam_loc, look_at):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = 12
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = 540, 960
    s.render.use_persistent_data = True
    w = bpy.data.worlds.new("w"); s.world = w; w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.004, 0.006, 0.02, 1)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); s.collection.objects.link(cam)
    cam.location = cam_loc
    cam.rotation_euler = (Vector(look_at) - Vector(cam_loc)).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 40; s.camera = cam
    sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); s.collection.objects.link(sun)
    sun.data.energy = sun_energy; sun.rotation_euler = sun_rot
    random.seed(7); star = mat((1, 1, 1), glow=2)
    base = sphere((0, 40, 0), 0.07, star)
    for _ in range(250):
        o = base.copy(); s.collection.objects.link(o)
        o.location = (random.uniform(-22, 22), random.uniform(30, 45), random.uniform(-30, 35))
    return s, cam, sun

# ---------- scenes: each returns update(t), t = 0..1 ----------
def scene_vanish():
    reset(3, (1.0, -0.6, 0), (0, -13, 0), (0, 0, 0.3))
    e = earth((0, 0, -1.4)); m = moon((1.1, 0, 2.6), 0.75)
    def up(t):
        e.rotation_euler.z = t * 1.2
        k = 1 if t < 0.6 else max(0.0, 1 - (t - 0.6) / 0.15)
        m.scale = (k, k, k); m.hide_render = k == 0
    return up

def scene_dark():
    s, cam, sun = reset(3, (1.2, -1.2, 0), (0, -12, 0), (0, 0, 0))
    e = earth(r=2.1)
    def up(t):
        e.rotation_euler.z = t * 1.5
        sun.rotation_euler = (1.2 - 2.6 * t * 0.3, -1.2 - 1.2 * t, 0)
        sun.data.energy = 3 - 2.3 * t
    return up

def scene_tide():
    reset(2.5, (0.7, 0.5, 0), (0, -12, 4.5), (0, 0, 0.5))
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=120, y_subdivisions=120, size=30)
    sea = bpy.context.object; sea.data.materials.append(mat((0.01, 0.12, 0.3), 0.25))
    base = [v.co.copy() for v in sea.data.vertices]
    sphere((-2, 14, 6), 1.2, mat((1, 0.55, 0.1), glow=3))
    def up(t):
        a = 0.6 * (1 - 0.72 * t)
        for v, b in zip(sea.data.vertices, base):
            v.co.z = a * math.sin(b.x * 0.9 + t * 14) * math.cos(b.y * 0.6 + t * 8)
        sea.data.update()
    return up

def scene_turtle():
    reset(1.2, (0.6, -0.4, 0), (0, -10, 4), (0, 0, 0.3))
    bpy.ops.mesh.primitive_plane_add(size=80)
    bpy.context.object.data.materials.append(noisy((0.25, 0.17, 0.08), (0.34, 0.25, 0.12), 60))
    g = mat((0.05, 0.28, 0.08)); skin = mat((0.2, 0.45, 0.15))
    parts = [sphere((0, 0, 0.55), 1, noisy((0.03, 0.14, 0.04), (0.12, 0.3, 0.06), 3), (1, 1.2, 0.55)),
             sphere((0, 1.45, 0.6), 0.42, skin)]
    for x in (-0.18, 0.18):
        parts.append(sphere((x, 1.72, 0.82), 0.08, mat((0.01, 0.01, 0.01), 0.1)))
    flips = [sphere((x, y, 0.2), 0.45, g, (1.4, 0.6, 0.25)) for x in (-1.05, 1.05) for y in (-0.7, 0.7)]
    start = [p.location.copy() for p in parts + flips]
    def up(t):
        ang = 0.9 * math.sin(t * 6)  # turtle raasto bhoole chhe
        for p, c in zip(parts + flips, start):
            p.location = (c.x * math.cos(ang) - c.y * math.sin(ang),
                          c.x * math.sin(ang) + c.y * math.cos(ang), c.z)
        for i, f in enumerate(flips):
            f.rotation_euler.z = ang + 0.4 * math.sin(t * 25 + i * 2)
        parts[0].rotation_euler.z = ang
    return up

def scene_wobble():
    reset(3, (1.1, -0.8, 0), (0, -13, 0), (0, 0, 0))
    e = earth(r=2)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=6.2)
    axis = bpy.context.object; axis.data.materials.append(mat((1, 0.6, 0.05), glow=2))
    def up(t):
        tilt = 0.4 + 0.45 * t * math.sin(t * 16)
        axis.rotation_euler = (0, tilt, 0)
        e.rotation_mode = "QUATERNION"
        from mathutils import Quaternion
        e.rotation_quaternion = Quaternion((0, 1, 0), tilt) @ Quaternion((0, 0, 1), t * 5)
    return up

SCENES = [scene_vanish, scene_dark, scene_tide, scene_turtle, scene_wobble]

def stamp(x):
    h, x = divmod(x, 3600); m, x = divmod(x, 60)
    return f"{int(h):02}:{int(m):02}:{x:06.3f}".replace(".", ",")

def main():
    if not PREVIEW:
        asyncio.run(speak())
    frame, clock, subs = 0, 0.0, []
    for i, (build, text) in enumerate(zip(SCENES, LINES)):
        secs = 8 if PREVIEW else duration(OUT / f"v{i}.mp3")
        n = math.ceil(secs * FPS)
        update = build()
        todo = [int(n * 0.4)] if PREVIEW else range(n)
        for f in todo:
            update(f / max(n - 1, 1))
            name = f"p{i}.png" if PREVIEW else f"{frame + f:05}.png"
            bpy.context.scene.render.filepath = str((FR / name).resolve())
            bpy.ops.render.render(write_still=True)
        length = n / FPS
        subs.append(f"{i+1}\n{stamp(clock)} --> {stamp(clock + length)}\n{text}\n")
        if not PREVIEW:  # voice ne scene jetli lambai aapo
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(OUT / f"v{i}.mp3"),
                            "-af", "apad", "-t", f"{length}", "-ar", "44100", "-ac", "2",
                            str(OUT / f"a{i}.wav")], check=True)
        frame += n; clock += length
    if PREVIEW:
        return
    (OUT / "subs.srt").write_text("\n".join(subs), encoding="utf-8")
    (OUT / "list.txt").write_text("".join(f"file 'a{i}.wav'\n" for i in range(len(LINES))))
    style = "FontName=Noto Sans Devanagari,FontSize=13,Bold=1,Outline=2,MarginV=45"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS),
        "-i", str(FR / "%05d.png"), "-f", "concat", "-safe", "0", "-i", str(OUT / "list.txt"),
        "-vf", f"scale=1080:1920,subtitles={OUT}/subs.srt:force_style='{style}'",
        "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
        "-shortest", str(OUT / "short.mp4")], check=True)
    print("Video ready:", OUT / "short.mp4")

main()
