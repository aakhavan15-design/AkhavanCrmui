"""Blender 4.x studio renderer for approved GLBs and synthetic validation scenes."""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import _cycles
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fixture_scene


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def configure_device(scene, request):
    if request not in {"auto", "cpu", "gpu"}:
        raise ValueError("device must be auto, cpu or gpu")
    if request != "cpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
                prefs.refresh_devices()
                devices = [d for d in prefs.devices if d.type == backend]
                if devices:
                    for dev in prefs.devices:
                        dev.use = dev.type == backend
                    scene.cycles.device = "GPU"
                    return backend
            except (TypeError, RuntimeError, ValueError):
                continue
    scene.cycles.device = "CPU"
    return "CPU"


def import_asset(base, item, scene):
    path = (base / item["model"]).resolve()
    if not item.get("approved_model") or hashlib.file_digest(path.open("rb"), "sha256").hexdigest() != item.get("sha256"):
        raise ValueError(f"{item['id']}: approved model and matching SHA-256 required")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True)
    imported = set(bpy.data.objects) - before
    if not any(o.type == "MESH" for o in imported):
        raise ValueError(f"{item['id']}: GLB has no mesh")
    root = bpy.data.objects.new(item["id"], None)
    scene.collection.objects.link(root)
    for obj in imported:
        if obj.parent is None:
            obj.parent = root
    root.location = item["position"]
    root.rotation_euler.z = math.radians(item.get("rotation", 0))


def add_maps(material, maps, base):
    nodes=material.node_tree.nodes
    link=material.node_tree.links.new
    shader=nodes["Principled BSDF"]
    uv=nodes.new("ShaderNodeTexCoord")
    for role, filename in maps.items():
        channel={"color":"Base Color","roughness":"Roughness","metalness":"Metallic","normal":"Normal"}[role]
        texture=nodes.new("ShaderNodeTexImage")
        texture.image=bpy.data.images.load(str((base/filename).resolve()),check_existing=True)
        if role!="color":
            texture.image.colorspace_settings.name="Non-Color"
        link(uv.outputs["UV"],texture.inputs["Vector"])
        if role=="normal":
            normal=nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value=.55
            link(texture.outputs["Color"],normal.inputs["Color"])
            link(normal.outputs["Normal"],shader.inputs[channel])
        else:
            link(texture.outputs["Color"],shader.inputs[channel])


def platform_material(spec, fallback, base):
    color = spec.get("color", fallback)
    material = fixture_scene.material("Studio surface", color, rough=spec.get("roughness", .44),
                                      metal=spec.get("metallic",0), transmission=spec.get("transmission",0),
                                      ior=spec.get("ior",1.46))
    if maps:=spec.get("maps"):
        add_maps(material,maps,base)
        return material
    texture = spec.get("texture")
    if texture is None:
        return material
    if texture not in {"limestone", "uncoated-paper", "brushed-metal"}:
        raise ValueError(f"Unknown physical surface texture: {texture}")
    node_tree = material.node_tree
    node = node_tree.nodes.new
    link = node_tree.links.new
    shader = node_tree.nodes["Principled BSDF"]
    coordinates = node("ShaderNodeTexCoord")
    grain = node("ShaderNodeTexNoise")
    grain.inputs["Scale"].default_value = 57 if texture == "limestone" else 140
    grain.inputs["Detail"].default_value = 3
    link(coordinates.outputs["Object"], grain.inputs["Vector"])
    tone = node("ShaderNodeValToRGB")
    tone.color_ramp.elements[0].color = (*(n*.72 for n in color), 1)
    tone.color_ramp.elements[1].color = (*(min(1, n*1.10) for n in color), 1)
    link(grain.outputs["Fac"], tone.inputs["Fac"])
    link(tone.outputs[0], shader.inputs["Base Color"])
    bump = node("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .22
    bump.inputs["Distance"].default_value = .025 if texture == "limestone" else .007
    link(grain.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], shader.inputs["Normal"])
    if texture == "brushed-metal":
        shader.inputs["Metallic"].default_value = .92
        shader.inputs["Anisotropic IOR Level"].default_value = .62
    return material


def main(path, output):
    spec = json.loads(path.read_text(encoding="utf-8"))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = spec.get("samples", 96)
    scene.cycles.adaptive_threshold = 0.035
    scene.cycles.use_denoising = spec.get("denoise", True) and getattr(_cycles, "with_openimagedenoise", True)
    scene.cycles.max_bounces = 12
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.render.resolution_x, scene.render.resolution_y = spec.get("resolution", [1800, 1400])
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = spec.get("transparent", False)
    scene.world = bpy.data.worlds.new("Studio ambience")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = spec.get("ambient", 0.23)
    if env:=spec.get("environment"):
        nodes=scene.world.node_tree.nodes
        link=scene.world.node_tree.links.new
        texture=nodes.new("ShaderNodeTexEnvironment")
        texture.image=bpy.data.images.load(str((path.parent/env["image"]).resolve()),check_existing=True)
        coordinates=nodes.new("ShaderNodeTexCoord")
        rotation=nodes.new("ShaderNodeVectorRotate")
        rotation.rotation_type="Z_AXIS"
        rotation.inputs["Angle"].default_value=math.radians(env.get("rotation_deg",0))
        link(coordinates.outputs["Normal"],rotation.inputs["Vector"])
        link(rotation.outputs["Vector"],texture.inputs["Vector"])
        link(texture.outputs["Color"],nodes["Background"].inputs["Color"])
        nodes["Background"].inputs["Strength"].default_value=env.get("strength",.8)
    scene.view_settings.view_transform = spec.get("view_transform","AgX")
    scene.view_settings.look = spec.get("look","AgX - Medium High Contrast")
    scene.view_settings.exposure = spec.get("exposure", 0)
    device = configure_device(scene, spec.get("device", "auto"))
    colors = fixture_scene.STUDIOS.get(spec.get("category"), fixture_scene.STUDIOS["coffee"])
    if "fixture" in spec:
        if spec.get("products"):
            raise ValueError("Keep synthetic fixtures separate from supplier scenes")
        fixture_scene.build(path.parent, spec, colors)
    elif spec.get("set_only"):
        if spec.get("products") or not spec.get("platforms") or not scene.render.film_transparent:
            raise ValueError("Set-only mode requires transparent output, physical platforms and no products")
    else:
        if not spec.get("products"):
            raise ValueError("Supply at least one approved model")
        for item in spec["products"]:
            import_asset(path.parent, item, scene)
    if not scene.render.film_transparent:
        fixture_scene.block("Seamless floor", (0, 0, -.06), (200, 200, .12),
                            fixture_scene.material("Set", spec.get("floor", colors[0]), rough=.31), .015)
    for platform in spec.get("platforms", []):
        fixture_scene.block("Studio riser", platform["position"], platform["dimensions"],
                            platform_material(platform, colors[1], path.parent), platform.get("bevel", .035))
    for light in spec.get("lights", fixture_scene.LIGHTS):
        data = bpy.data.lights.new(light["name"], "AREA")
        data.energy = light["watts"]
        data.color = light.get("color", (1, 1, 1))
        data.shape = "RECTANGLE"
        data.size = light["size"]
        data.size_y = light.get("height", data.size)
        obj = bpy.data.objects.new(light["name"], data)
        scene.collection.objects.link(obj)
        obj.location = light["position"]
        aim(obj, light["target"])
    camera = spec.get("camera", {})
    bpy.ops.object.camera_add(location=camera.get("position", (1.65, -8.4, 3.6)))
    scene.camera = bpy.context.object
    aim(scene.camera, camera.get("target", (0, 0, 1)))
    scene.camera.data.lens = camera.get("lens", 58)
    if "orthographic_scale" in camera:
        scene.camera.data.type = "ORTHO"
        scene.camera.data.ortho_scale = camera["orthographic_scale"]
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if scene.render.film_transparent else "RGB"
    scene.render.filepath = str(output)
    for _attempt in range(3):
        try:
            bpy.ops.render.render(write_still=True)
            break
        except RuntimeError as error:
            if "no OpenImageDenoise support" in str(error) and scene.cycles.use_denoising:
                scene.cycles.use_denoising = False
            elif device != "CPU":
                device = configure_device(scene, "cpu")
            else:
                raise
    else:
        raise RuntimeError("Cycles exhausted device and denoising fallbacks")
    output.with_suffix(".render.json").write_text(json.dumps({
        "engine": "Cycles", "device": device, "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "samples": scene.cycles.samples, "set_only": bool(spec.get("set_only")), "environment": spec.get("environment"), "view_transform": scene.view_settings.view_transform, "denoised": scene.cycles.use_denoising, "synthetic": "fixture" in spec or spec.get("synthetic",False), "blender": bpy.app.version_string,
    }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    scene_path, output_path = sys.argv[sys.argv.index("--") + 1:]
    main(Path(scene_path).resolve(), Path(output_path).resolve())
