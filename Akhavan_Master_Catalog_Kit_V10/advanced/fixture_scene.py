"""Blender scene geometry for explicitly synthetic test assets."""
import math
import random

import bpy
from mathutils import Matrix, Vector

STUDIOS = {
    "beverage": ((.65, .34, .18), (.78, .44, .23)),
    "coffee": ((.16, .075, .047), (.31, .17, .095)),
    "detergent": ((.22, .39, .59), (.39, .58, .77)),
    "spice": ((.51, .28, .15), (.73, .49, .30)),
    "legume": ((.31, .34, .23), (.54, .52, .31)),
}
LIGHTS = [
    dict(name="Key softbox", position=(-3.6, -4.4, 5.2), target=(0, 0, .8), watts=690, size=3, height=4.4, color=(1, .89, .78)),
    dict(name="Fill strip", position=(4, -2.0, 2.8), target=(0, 0, .9), watts=330, size=1.1, height=4, color=(.78, .88, 1)),
    dict(name="Backdrop wash", position=(-2, 4.0, 5.5), target=(0, 5, 0), watts=690, size=6, height=3),
    dict(name="Rim softbox", position=(.9, 3.1, 4.8), target=(0, 0, 1), watts=970, size=3.6, height=1.7),
]


def material(name, color, rough=.35, metal=0, transmission=0, ior=1.46, texture=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    surface = nodes.get("Principled BSDF")
    surface.inputs["Base Color"].default_value = (*color, 1)
    surface.inputs["Roughness"].default_value = rough
    surface.inputs["Metallic"].default_value = metal
    surface.inputs["Transmission Weight"].default_value = transmission
    surface.inputs["IOR"].default_value = ior
    if texture:
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 110
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .25
        bump.inputs["Distance"].default_value = texture
        mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        mat.node_tree.links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    return mat


def block(name, pos, dimensions, mat, bevel=.05):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modifier = obj.modifiers.new("Rounded manufacturing edges", "BEVEL")
    modifier.width = bevel
    modifier.segments = 4
    obj.modifiers.new("Weighted surface normals", "WEIGHTED_NORMAL")
    obj.data.materials.append(mat)
    return obj


def lathe(name, profile, loc, mat, sides=96, sector=None):
    verts, faces = [], []
    start, stop = sector or (0, 2 * math.pi)
    count = sides + 1 if sector else sides
    for radius, z in profile:
        verts.extend((radius * math.cos(start + (stop-start)*i/sides),
                      radius * math.sin(start + (stop-start)*i/sides), z) for i in range(count))
    for j in range(len(profile)-1):
        for i in range(sides):
            k = (i+1) % count
            faces.append((j*count+i, j*count+k, (j+1)*count+k, (j+1)*count+i))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.data.materials.append(mat)
    for p in mesh.polygons:
        p.use_smooth = True
    if sector:
        uv = mesh.uv_layers.new()
        for polygon in mesh.polygons:
            for loop in polygon.loop_indices:
                j, i = divmod(mesh.loops[loop].vertex_index, count)
                uv.data[loop].uv = (i / sides, j / (len(profile)-1))
    return obj


def label(path):
    mat = material("Printed stock", (.8, .77, .70), rough=.48)
    image = mat.node_tree.nodes.new("ShaderNodeTexImage")
    image.image = bpy.data.images.load(str(path), check_existing=True)
    image.extension = "EXTEND"
    mat.node_tree.links.new(image.outputs["Color"], mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    return mat


def oval(name, loc, scale, mat, rotation=0):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    ob.rotation_euler.z = rotation
    ob.data.materials.append(mat)
    for face in ob.data.polygons:
        face.use_smooth = True
    return ob


def bottles(kind, loc, height, radius, label_mat, variant):
    x, y, z = loc
    if kind == "detergent":
        body = material("Opaque HDPE", (.62, .79, .89) if variant else (.83, .91, .94), rough=.25)
        lathe("Molded body", [(0,0),(.88*radius,0),(radius,.05),(radius,height*.57),(.89*radius,height*.69),
                            (.48*radius,height*.80),(.43*radius,height*.89),(0,height*.89)], loc, body)
        cap = material("Tinted injection plastic", (.034,.19,.37) if variant else (.065,.32,.40), rough=.25)
        block("Sprayer housing", (x+.04,y,z+height*.94), (radius*1.52,radius*.92,height*.19), cap, .045)
        trigger = block("Trigger", (x+radius*.59,y-.02,z+height*.83), (.075,.115,.22), cap, .022)
        trigger.rotation_euler.y = -.36
        low, high = .16, .54
    else:
        cap = material("Anodized aluminum", (.15,.145,.12), rough=.29, metal=.75)
        neck = .62*radius if kind == "beverage" else .93*radius
        shoulder = .76 if kind == "beverage" else .87
        outer = [(0,.012),(.85*radius,.012),(radius,.065),(radius,height*shoulder),
                 (.94*radius,height*(shoulder+.025)),(neck,height*.88),(neck,height*.95)]
        inner = [(r*.934, h if h > .07 else h+.04) for r,h in reversed(outer)]
        glass = material("Bottle glass", (.93,.98,.95), rough=.055, transmission=1)
        lathe("Glass shell", outer + inner, loc, glass)
        if kind == "beverage":
            tint = (.99,.47,.12) if not variant else (.75,.15,.043)
            juice = material("Cloudy citrus juice", tint, rough=.26, transmission=.31, ior=1.34)
            lathe("Liquid fill", [(0,.063),(.84*radius,.063),(.931*radius,.084),
                                 (.931*radius,height*.747),(.91*radius,height*.755),(0,height*.753)], loc, juice)
        else:
            grain = material("Ground ingredient", (.45,.15,.033) if not variant else (.47,.27,.078),
                             rough=.79, texture=.038)
            lathe("Ground spice fill", [(0,.07),(.93*radius,.07),(.93*radius,height*.72),(0,height*.76)], loc, grain)
        lathe("Lid", [(0,height*.894),(neck*1.04,height*.894),(neck*1.13,height*.912),
                      (neck*1.13,height*.988),(neck*1.065,height),(0,height)], loc, cap, sides=80)
        for i in range(52):
            angle = i*math.tau/52
            ob = block("Lid knurl", (x+math.cos(angle)*neck*1.124,y+math.sin(angle)*neck*1.124,z+height*.951),
                       (.021,.009,height*.046), cap, .003)
            ob.rotation_euler.z = angle
        low, high = (.17,.62) if kind == "beverage" else (.16,.64)
    lathe("Label wrap", [(radius+.002,height*low),(radius+.002,height*high)],
          loc, label_mat, sector=(-2.89,-.24))


def pouch(loc, height, width, mat, print_mat):
    x,y,z = loc
    rows = [(0,.83,.18),(.05,1,.31),(.26,1,.30),(.64,.99,.24),(.89,.97,.15),(1,.98,.05)]
    verts, faces = [], []
    for h, w, depth in rows:
        for i in range(32):
            a = i*math.tau/32
            c,s = math.cos(a),math.sin(a)
            verts.append((math.copysign(abs(c)**.44,c)*width*w/2,
                          math.copysign(abs(s)**.70,s)*width*depth/2,height*h))
    faces.append(tuple(reversed(range(32))))
    for j in range(len(rows)-1):
        for i in range(32):
            k=(i+1)%32
            faces.append((32*j+i,32*j+k,32*(j+1)+k,32*(j+1)+i))
    faces.append(tuple(range(len(verts)-32,len(verts))))
    mesh=bpy.data.meshes.new("Formed pouch")
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob=bpy.data.objects.new("Gusseted flexible pouch",mesh)
    bpy.context.collection.objects.link(ob)
    ob.location=loc
    ob.data.materials.append(mat)
    for f in mesh.polygons:
        f.use_smooth = len(f.vertices)==4
    sub=ob.modifiers.new("Formed film", "SUBSURF")
    sub.levels = sub.render_levels = 2
    panel = block("Printed face", (x,y-width*.149,z+height*.50), (width*.72,.012,height*.48), print_mat, .006)
    uv = panel.data.uv_layers.active
    for loop in panel.data.loops:
        v=panel.data.vertices[loop.vertex_index].co
        uv.data[loop.index].uv=(v.x/(width*.72)+.5,v.z/(height*.48)+.5)
    block("Heat sealed top", (x,y,z+height*.978), (width*.94,.058,.040), mat, .016)


def ingredients(kind):
    rng = random.Random(116)
    if kind == "detergent":
        block("Blue stage", (1,.45,.145), (1.62,1.66,.29), material("Porcelain blue",(.34,.55,.72),rough=.39))
        return
    if kind == "beverage":
        rind=material("Citrus peel",(.77,.21,.023),rough=.48,texture=.03)
        flesh=material("Citrus pulp",(.98,.44,.066),rough=.44,transmission=.12,texture=.043)
        pith=material("Citrus pith",(.92,.73,.37),rough=.60)
        for pos, angle in [((-1.27,-.55,.18),67),((1.32,-.54,.12),17)]:
            center = Vector(pos)
            orient=Matrix.Rotation(math.radians(angle),3,"X")
            for r, dz, th, mat in [(.37,0,.063,rind),(.345,.061,.012,pith),(.314,.074,.013,flesh)]:
                profile=[(0,-th),(r*.96,-th),(r,0),(r*.96,th),(0,th)]
                ob=lathe("Citrus cross section",profile,center+orient@Vector((0,0,dz)),mat)
                ob.rotation_euler.x=math.radians(angle)
            for i in range(9):
                a=i*math.tau/9
                pos2=center+orient@Vector((math.cos(a)*.161,math.sin(a)*.161,.089))
                ob=oval("Segment membrane",pos2,(.15,.007,.006),pith)
                ob.rotation_euler=(orient@Matrix.Rotation(a,3,"Z")).to_euler()
        return
    bowl=material("Stoneware",(.46,.29,.15) if kind=="coffee" else (.61,.48,.30),rough=.46,texture=.015)
    cx,cy=1.18,-.60
    lathe("Ingredient bowl",[(0,.03),(.21,.03),(.38,.09),(.45,.22),(.44,.248),(.414,.22),(.37,.11),(.18,.065),(0,.065)],
          (cx,cy,0),bowl)
    variations = {
        "coffee": [(.085,.028,.011),(.13,.049,.018),(.064,.021,.009)],
        "legume": [(.60,.45,.23),(.41,.25,.092),(.51,.36,.15)],
        "spice": [(.43,.11,.029),(.19,.088,.032),(.63,.29,.063)],
    }
    mats=[material("Ingredient",c,rough=.57,texture=.012) for c in variations[kind]]
    seam_mat = material("Roasted bean seam", (.027,.008,.003), rough=.60)
    for i in range(110):
        a=rng.uniform(0,math.tau)
        r=(.27 if i<89 else .79)*math.sqrt(rng.random())
        x,y=cx+math.cos(a)*r,cy+math.sin(a)*r
        if i>=89 and r<.46:
            continue
        z=.157+(1-r/.30)*.074+rng.random()*.025 if i<89 else .036
        shape=(.058,.035,.025) if kind=="coffee" else (.040,.032,.024)
        rot=rng.uniform(0,math.tau)
        oval("Roasted bean" if kind=="coffee" else "Whole ingredient", (x,y,z),shape,rng.choice(mats),rot)
        if kind=="coffee":
            oval("Bean seam",(x,y,z+.024),(.036,.004,.004),seam_mat,rot)


def build(root, spec, colors):
    kind=spec["category"]
    if spec["fixture"] == "hero":
        ingredients(kind)
        slots=[(-.62,-.25,0),( .52,.39,.29 if kind=="detergent" else 0)]
    else:
        slots=[(0,0,0)]
    for i,loc in enumerate(slots):
        variant=spec.get("variant",i)
        paper=label(root/f"{kind}_{variant}.png")
        h=2.12 if not variant else 1.77
        if kind in {"coffee","legume"}:
            mat=material("Laminated kraft film",(.37,.22,.11) if not variant else (.59,.40,.23), rough=.42,texture=.02)
            pouch(loc,h,.94 if not variant else .84,mat,paper)
        else:
            bottles(kind,loc,h,.40 if not variant else .36,paper,variant)
