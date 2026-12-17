"""하급 철검 (SM_IronSword) 생성 스크립트.

레안이 대장간에서 받는 평범한 철검. 연철로 대충 두드려 만든 싸구려 검이라
날에 이가 빠져 있고, 두께와 폭이 고르지 않다.

실행: python3 Art/scripts/make_iron_sword.py Art
결과: Art/Blender/IronSword.blend, Art/Export/SM_IronSword.fbx, Art/previews/*.png

좌표 기준 (언리얼 무기 소켓에 바로 붙일 수 있게):
- 단위 미터, 원점은 손잡이 가운데(손으로 쥐는 곳)
- 칼끝은 +Z 방향, 날의 폭은 X축, 두께는 Y축
"""

import math
import random
import sys
from pathlib import Path

import bpy  # bpy를 먼저 불러야 bmesh를 쓸 수 있다
import bmesh
from mathutils import Vector

OUT = Path(sys.argv[-1]) if len(sys.argv) > 1 else Path("Art")
for sub in ("Blender", "Export", "previews"):
    (OUT / sub).mkdir(parents=True, exist_ok=True)
random.seed(7)

# 치수 (미터). 중세 아밍 소드 크기 기준
BLADE_LEN = 0.74
BLADE_W_BASE = 0.046
BLADE_W_TIP_START = 0.030
POINT_LEN = 0.09
THICK_BASE = 0.0058
THICK_TIP = 0.0030
GRIP_LEN = 0.105
GRIP_R = 0.0155
GUARD_W, GUARD_H, GUARD_D = 0.185, 0.024, 0.020
POMMEL_R, POMMEL_T = 0.026, 0.022

GRIP_BOTTOM = -GRIP_LEN / 2
GRIP_TOP = GRIP_LEN / 2
BLADE_START = GRIP_TOP + GUARD_H


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_material(name, base, metallic, rough, noise_scale=40.0, rough_var=0.25, dark_spots=0.0):
    """미리보기용 절차적 재질. 언리얼에서는 같은 이름의 재질 슬롯에 실제 재질을 다시 연결한다."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Metallic"].default_value = metallic

    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = noise_scale
    tex.inputs["Detail"].default_value = 8.0

    rough_map = nt.nodes.new("ShaderNodeMapRange")
    rough_map.inputs["To Min"].default_value = rough - rough_var / 2
    rough_map.inputs["To Max"].default_value = rough + rough_var / 2
    nt.links.new(tex.outputs["Fac"], rough_map.inputs["Value"])
    nt.links.new(rough_map.outputs["Result"], bsdf.inputs["Roughness"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.45
    ramp.color_ramp.elements[1].position = 0.75
    dark = [c * (1.0 - dark_spots) for c in base]
    ramp.color_ramp.elements[0].color = (*base, 1.0)
    ramp.color_ramp.elements[1].color = (*dark, 1.0)
    nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.0005
    nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def blade_profile(t):
    """t: 0(날 밑동) ~ 1(칼끝). 반폭과 반두께를 돌려준다."""
    straight = 1.0 - POINT_LEN / BLADE_LEN
    if t <= straight:
        k = t / straight
        half_w = (BLADE_W_BASE + (BLADE_W_TIP_START - BLADE_W_BASE) * k) / 2
    else:
        k = (t - straight) / (1.0 - straight)
        # 칼끝은 살짝 볼록한 곡선으로 좁아진다
        half_w = BLADE_W_TIP_START / 2 * math.cos(k * math.pi / 2) ** 0.8
    half_t = (THICK_BASE + (THICK_TIP - THICK_BASE) * t) / 2
    return half_w, half_t


def make_blade(mat):
    """마름모 단면을 날 길이 방향으로 이어 붙인다. 날에는 이 빠진 자국을 무작위로 낸다."""
    stations = 240
    bm = bmesh.new()

    # 이 빠진 자국: (위치 t, 깊이, 폭) — 양쪽 날에 따로
    nicks = {side: [(random.uniform(0.05, 0.85), random.uniform(0.0008, 0.0024), random.uniform(0.010, 0.030))
                    for _ in range(random.randint(5, 8))] for side in (-1, 1)}

    def nick_depth(side, z_along):
        d = 0.0
        for pos, depth, width in nicks[side]:
            dz = abs(z_along - pos * BLADE_LEN)
            if dz < width / 2:
                d = max(d, depth * 0.5 * (1.0 + math.cos(math.pi * dz / (width / 2))))
        return d

    rings = []
    for i in range(stations):
        t = i / (stations - 1)
        z = BLADE_START + t * BLADE_LEN
        half_w, half_t = blade_profile(t)
        # 손으로 두드린 흔적: 두께와 폭이 아주 조금씩 출렁인다
        wobble = 1.0 + 0.04 * math.sin(t * 37.0) * math.sin(t * 11.0)
        ht = half_t * wobble
        lw = max(half_w - nick_depth(-1, t * BLADE_LEN), half_w * 0.35)
        rw = max(half_w - nick_depth(1, t * BLADE_LEN), half_w * 0.35)
        if i == stations - 1:
            rings.append([bm.verts.new((0.0, 0.0, z))])
            continue
        # 단면 6점: 왼날 끝, 왼쪽 면, 중심 능선, 오른쪽 면, 오른날 끝 (앞뒤)
        ring = [
            bm.verts.new((-lw, 0.0, z)),
            bm.verts.new((-lw * 0.45, ht * 0.8, z)),
            bm.verts.new((0.0, ht, z)),
            bm.verts.new((rw * 0.45, ht * 0.8, z)),
            bm.verts.new((rw, 0.0, z)),
            bm.verts.new((rw * 0.45, -ht * 0.8, z)),
            bm.verts.new((0.0, -ht, z)),
            bm.verts.new((-lw * 0.45, -ht * 0.8, z)),
        ]
        rings.append(ring)

    n = 8
    for a, b in zip(rings[:-2], rings[1:-1]):
        for k in range(n):
            bm.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    tip = rings[-1][0]
    last = rings[-2]
    for k in range(n):
        bm.faces.new((last[k], last[(k + 1) % n], tip))
    bm.faces.new(list(reversed(rings[0])))  # 밑동 마개 (가드에 가려짐)

    mesh = bpy.data.meshes.new("Blade")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Blade", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = False
    return obj


def add_bevel(obj, width, segments=2):
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"


def make_guard(mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, GRIP_TOP + GUARD_H / 2))
    obj = bpy.context.active_object
    obj.name = "Guard"
    obj.scale = (GUARD_W, GUARD_D, GUARD_H)
    bpy.ops.object.transform_apply(scale=True)
    # 양 끝을 조금 가늘게: 대장장이가 끝을 두드려 늘인 모양
    for v in obj.data.vertices:
        if abs(v.co.x) > GUARD_W * 0.4:
            v.co.y *= 0.75
            v.co.z = (v.co.z - (GRIP_TOP + GUARD_H / 2)) * 0.8 + (GRIP_TOP + GUARD_H / 2)
    add_bevel(obj, 0.003)
    obj.data.materials.append(mat)
    return obj


def make_grip(mat):
    """가죽을 비스듬히 감은 손잡이. 나선을 따라 반지름을 살짝 부풀려 감은 자국을 낸다."""
    segs, rings = 24, 32
    bm = bmesh.new()
    grid = []
    for j in range(rings + 1):
        z = GRIP_BOTTOM + GRIP_LEN * j / rings
        swell = 1.0 + 0.08 * math.cos(z / GRIP_LEN * math.pi)  # 가운데가 살짝 두툼함
        row = []
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            band = 0.5 + 0.5 * math.cos(ang + z / GRIP_LEN * 2 * math.pi * 9)
            r = GRIP_R * swell * (1.0 + 0.05 * band)
            row.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        grid.append(row)
    for a, b in zip(grid[:-1], grid[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    bm.faces.new(list(reversed(grid[0])))
    bm.faces.new(grid[-1])
    mesh = bpy.data.meshes.new("Grip")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Grip", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def make_pommel(mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=POMMEL_R, depth=POMMEL_T,
                                        location=(0, 0, GRIP_BOTTOM - POMMEL_T / 2),
                                        rotation=(math.radians(90), 0, 0))
    obj = bpy.context.active_object
    obj.name = "Pommel"
    add_bevel(obj, 0.004, 3)
    obj.data.materials.append(mat)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def join_and_finish(objs):
    for o in objs:
        bpy.context.view_layer.objects.active = o
        for m in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    sword = bpy.context.active_object
    sword.name = "SM_IronSword"
    # 원점: 손잡이 가운데
    bpy.context.scene.cursor.location = (0, 0, 0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    # UV: 텍스처를 다시 입힐 수 있게 자동 전개
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    return sword


def setup_render(sword):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    # 카메라에는 어두운 배경, 금속 반사에는 위가 밝은 스튜디오 조명이 보이게 한다
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    out = nt.nodes["World Output"]
    for n in list(nt.nodes):
        if n != out:
            nt.nodes.remove(n)
    path = nt.nodes.new("ShaderNodeLightPath")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    grad = nt.nodes.new("ShaderNodeValToRGB")
    grad.color_ramp.elements[0].position = 0.35
    grad.color_ramp.elements[0].color = (0.02, 0.02, 0.022, 1)
    grad.color_ramp.elements[1].position = 0.75
    grad.color_ramp.elements[1].color = (0.55, 0.55, 0.58, 1)
    map_z = nt.nodes.new("ShaderNodeMapRange")
    map_z.inputs["From Min"].default_value = -1.0
    env = nt.nodes.new("ShaderNodeBackground")
    env.inputs["Strength"].default_value = 0.8
    backdrop = nt.nodes.new("ShaderNodeBackground")
    backdrop.inputs["Color"].default_value = (0.03, 0.03, 0.034, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(coord.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], map_z.inputs["Value"])
    nt.links.new(map_z.outputs["Result"], grad.inputs["Fac"])
    nt.links.new(grad.outputs["Color"], env.inputs["Color"])
    nt.links.new(path.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(env.outputs["Background"], mix.inputs[1])
    nt.links.new(backdrop.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])

    def light(name, loc, energy, size, color=(1, 1, 1)):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = size
        data.color = color
        obj = bpy.data.objects.new(name, data)
        obj.location = loc
        bpy.context.collection.objects.link(obj)
        direction = Vector((0, 0, 0.35)) - Vector(loc)
        obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    light("Key", (0.9, -1.2, 1.2), 45, 0.8, (1.0, 0.93, 0.85))
    light("Rim", (-1.0, 1.0, 0.9), 35, 0.6, (0.8, 0.88, 1.0))
    light("Fill", (-0.8, -1.4, 0.1), 8, 1.2)

    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_view(cam, loc, target, lens, path):
    cam.location = loc
    cam.data.lens = lens
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def main():
    reset_scene()
    iron = make_material("M_Iron_Wrought", (0.30, 0.29, 0.28), 1.0, 0.55, noise_scale=55, dark_spots=0.55)
    leather = make_material("M_Leather_Dark", (0.13, 0.075, 0.045), 0.0, 0.7, noise_scale=120, dark_spots=0.3)

    parts = [make_blade(iron), make_guard(iron), make_grip(leather), make_pommel(iron)]
    sword = join_and_finish(parts)

    dims = sword.dimensions
    print(f"SM_IronSword 크기: 폭 {dims.x*100:.1f}cm, 두께 {dims.y*100:.1f}cm, 길이 {dims.z*100:.1f}cm, "
          f"삼각형 {sum(len(p.vertices) - 2 for p in sword.data.polygons)}개")

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "Blender" / "IronSword.blend"))
    bpy.ops.export_scene.fbx(filepath=str(OUT / "Export" / "SM_IronSword.fbx"), use_selection=True,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, add_leaf_bones=False)

    # 미리보기: 칼을 눕혀 전체 모습, 그리고 이 빠진 날 확대
    sword.rotation_euler = (0, math.radians(90), math.radians(8))
    sword.location = (-0.36, 0.0, 0.35)
    cam = setup_render(sword)
    render_view(cam, (0.0, -1.55, 0.45), (0.0, 0.0, 0.35), 50, OUT / "previews" / "IronSword_full.png")
    render_view(cam, (-0.05, -0.42, 0.42), (-0.05, 0.0, 0.35), 70, OUT / "previews" / "IronSword_edge.png")


main()
