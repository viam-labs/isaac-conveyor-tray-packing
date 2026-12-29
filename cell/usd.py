"""Builders for the cell's USD files. Needs only usd-core and numpy: PhysX-specific settings are written by attribute name."""
import math

import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade

from cell import layout as L

ITERS = 8  # solver position iterations for parts and trays
FRICTION = dict(steel=.3, belt=.6, abs=.35, tray=.3, rail=.15, floor=.6)


def new_stage(path, root):
    st = Usd.Stage.CreateNew(str(path)); UsdGeom.SetStageMetersPerUnit(st, 1); UsdGeom.SetStageUpAxis(st, UsdGeom.Tokens.z); st.SetDefaultPrim(UsdGeom.Xform.Define(st, root).GetPrim()); return st


def physx(prim, api, **attrs):
    """Apply a PhysX schema by name and set its attributes: physx(prim, "PhysxCollisionAPI", **{"physxCollision:contactOffset": .0005})."""
    prim.AddAppliedSchema(api)
    for k, v in attrs.items():
        t = Sdf.ValueTypeNames.Bool if isinstance(v, bool) else Sdf.ValueTypeNames.Int if isinstance(v, int) else Sdf.ValueTypeNames.Float if isinstance(v, float) else Sdf.ValueTypeNames.Token if isinstance(v, str) else Sdf.ValueTypeNames.Vector3f
        prim.CreateAttribute(k, t, False).Set(v)


def material(st, path, mu):
    m = UsdShade.Material.Define(st, path); a = UsdPhysics.MaterialAPI.Apply(m.GetPrim()); a.CreateStaticFrictionAttr(mu * 1.1); a.CreateDynamicFrictionAttr(mu); a.CreateRestitutionAttr(0.)
    physx(m.GetPrim(), "PhysxMaterialAPI", **{"physxMaterial:frictionCombineMode": "average"}); return m


def collide(prim, mat, contact=.0005):
    UsdPhysics.CollisionAPI.Apply(prim); physx(prim, "PhysxCollisionAPI", **{"physxCollision:contactOffset": float(contact), "physxCollision:restOffset": 0.})
    UsdShade.MaterialBindingAPI.Apply(prim).Bind(mat, UsdShade.Tokens.weakerThanDescendants, "physics")


def box(st, path, c, size, mat=None, colour=(.6, .62, .65), belt=None):
    b = UsdGeom.Cube.Define(st, path); b.CreateSizeAttr(1.); b.CreateExtentAttr([Gf.Vec3f(-.5), Gf.Vec3f(.5)]); b.AddTranslateOp().Set(Gf.Vec3d(*map(float, c))); b.AddOrientOp().Set(Gf.Quatf(1)); b.AddScaleOp().Set(Gf.Vec3f(*map(float, size))); b.CreateDisplayColorAttr([Gf.Vec3f(*colour)])
    if mat is not None:
        collide(b.GetPrim(), mat)
    if belt is not None:  # a belt is a body that stays put while its surface carries what lies on it
        UsdPhysics.RigidBodyAPI.Apply(b.GetPrim()).CreateKinematicEnabledAttr(True)
        physx(b.GetPrim(), "PhysxSurfaceVelocityAPI", **{"physxSurfaceVelocity:surfaceVelocityEnabled": True, "physxSurfaceVelocity:surfaceVelocityLocalSpace": False, "physxSurfaceVelocity:surfaceVelocity": Gf.Vec3f(*map(float, belt))})
    return b


def solid(layers):
    """Points and faces of the convex solid through polygons at rising heights."""
    n = len(layers[0][0]); k = len(layers); pts = [(float(x), float(y), float(z)) for poly, z in layers for x, y in poly]
    return pts, [list(range(n - 1, -1, -1)), list(range((k - 1) * n, k * n))] + [[j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i] for j in range(k - 1) for i in range(n)]


def prism(st, path, layers, mat=None, colour=(.6, .62, .65), show=True):
    """Convex solid through polygons at rising heights. Its collider is its own hull, exact as long as the solid is convex."""
    pts, faces = solid(layers); m = UsdGeom.Mesh.Define(st, path); m.CreatePointsAttr([Gf.Vec3f(*p) for p in pts]); m.CreateFaceVertexCountsAttr([len(f) for f in faces]); m.CreateFaceVertexIndicesAttr([i for f in faces for i in f])
    m.CreateSubdivisionSchemeAttr("none"); m.CreateDisplayColorAttr([Gf.Vec3f(*colour)]); a = np.array(pts); m.CreateExtentAttr([Gf.Vec3f(*map(float, a.min(0))), Gf.Vec3f(*map(float, a.max(0)))])
    if not show:
        m.CreatePurposeAttr(UsdGeom.Tokens.guide)
    if mat is not None:
        collide(m.GetPrim(), mat); UsdPhysics.MeshCollisionAPI.Apply(m.GetPrim()).CreateApproximationAttr("convexHull")
    return m


def body(prim, mass, com, sleeps=True):
    UsdPhysics.RigidBodyAPI.Apply(prim); m = UsdPhysics.MassAPI.Apply(prim); m.CreateMassAttr(float(mass)); m.CreateCenterOfMassAttr(Gf.Vec3f(*map(float, com)))
    physx(prim, "PhysxRigidBodyAPI", **{"physxRigidBody:solverPositionIterationCount": ITERS, "physxRigidBody:solverVelocityIterationCount": 1, "physxRigidBody:maxDepenetrationVelocity": 1.})
    if not sleeps:  # a body that has fallen asleep in a vacuum tool stays hanging in the air when the tool lets go: parts never sleep
        physx(prim, "PhysxRigidBodyAPI", **{"physxRigidBody:sleepThreshold": 0., "physxRigidBody:stabilizationThreshold": 0.})


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def tray_shapes():
    """The tray as convex pieces in the tray frame (origin: middle of the footprint, on the bottom face). Each: (name, layers for prism())."""
    X, Y, H = L.TRAY; f = H - L.POCKET_DEPTH; c, bv = L.CLEAR, L.BEVEL; pl, pw = L.PART[0] + 2 * c, L.PART[1] + 2 * c; zb = H - bv
    out = [("floor", [(rect(-X / 2, X / 2, -Y / 2, Y / 2), 0.), (rect(-X / 2, X / 2, -Y / 2, Y / 2), f)])]
    ys = [-Y / 2] + [e for r in range(L.ROWS) for e in ((r - (L.ROWS - 1) / 2) * L.ROW_PITCH - pw / 2, (r - (L.ROWS - 1) / 2) * L.ROW_PITCH + pw / 2)] + [Y / 2]
    xs = [-X / 2] + [e for k in range(L.COLS) for e in ((k - (L.COLS - 1) / 2) * L.COL_PITCH - pl / 2, (k - (L.COLS - 1) / 2) * L.COL_PITCH + pl / 2)] + [X / 2]
    # walls along the tray, bevelled at the top on the sides that face a pocket. Beside every pocket each wall has a finger recess down to the pocket floor:
    # a slot right through the middle wall, a notch FINGER_IN deep in an outside wall (a full-height rim stays outside it)
    cut = [-X / 2] + [e for k in range(L.COLS) for e in ((k - (L.COLS - 1) / 2) * L.COL_PITCH - L.FINGER_W / 2, (k - (L.COLS - 1) / 2) * L.COL_PITCH + L.FINGER_W / 2)] + [X / 2]
    for i in range(0, len(ys), 2):
        y0, y1 = ys[i], ys[i + 1]; b0, b1 = (bv if i > 0 else 0.), (bv if i + 2 < len(ys) else 0.)
        if i == 0:
            out.append((f"rim{i//2}", [(rect(-X / 2, X / 2, y0, y1 - L.FINGER_IN), f), (rect(-X / 2, X / 2, y0, y1 - L.FINGER_IN), H)])); y0 = y1 - L.FINGER_IN
        elif i + 2 == len(ys):
            out.append((f"rim{i//2}", [(rect(-X / 2, X / 2, y0 + L.FINGER_IN, y1), f), (rect(-X / 2, X / 2, y0 + L.FINGER_IN, y1), H)])); y1 = y0 + L.FINGER_IN
        for j in range(0, len(cut), 2):
            x0, x1 = cut[j], cut[j + 1]; c0, c1 = (bv if j > 0 else 0.), (bv if j + 2 < len(cut) else 0.)
            out.append((f"long{i//2}_{j//2}", [(rect(x0, x1, y0, y1), f), (rect(x0, x1, y0, y1), zb), (rect(x0 + c0, x1 - c1, y0 + b0, y1 - b1), H)]))
    for r in range(L.ROWS):  # ribs across, one pocket row at a time
        y0, y1 = ys[1 + 2 * r], ys[2 + 2 * r]
        for i in range(0, len(xs), 2):
            x0, x1 = xs[i], xs[i + 1]; b0, b1 = (bv if i > 0 else 0.), (bv if i + 2 < len(xs) else 0.)
            out.append((f"rib{r}_{i//2}", [(rect(x0, x1, y0, y1), f), (rect(x0, x1, y0, y1), zb), (rect(x0 + b0, x1 - b1, y0, y1), H)]))
    leg = L.CUT + 2 * c - c * math.sqrt(2)  # the key: fills the pocket corner that the part's cut corner leaves free, with the same clearance
    for k, (px, py) in enumerate(L.pockets()):
        cx, cy = px + pl / 2, py + pw / 2; tri = lambda g: [(cx - g, cy), (cx, cy - g), (cx, cy)]
        out.append((f"key{k}", [(tri(leg), f), (tri(leg), zb), (tri(leg - bv * math.sqrt(2)), H)]))
    return out


TEX = "./tex/"  # textures sit beside the USD files


def surface(st, path, colour, rough=.5, metal=0., glow=None):
    m = UsdShade.Material.Define(st, path); sh = UsdShade.Shader.Define(st, path + "/s"); sh.CreateIdAttr("UsdPreviewSurface")
    sh.CreateInput("diffuseColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*colour)); sh.CreateInput("roughness", Sdf.ValueTypeNames.Float).Set(float(rough)); sh.CreateInput("metallic", Sdf.ValueTypeNames.Float).Set(float(metal))
    if glow is not None:
        sh.CreateInput("emissiveColor", Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*glow))
    m.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), "surface"); return m


def pbr(st, path, tex=None, colour=(1., 1., 1.), rough=.5, metal=0., tint=None, bump=1., project=None, scale=(1., 1.), maps=True):
    """OmniPBR material (named, not copied: the renderer supplies it). tex: texture set name. project "world" lays the texture on by position, for boxes."""
    m = UsdShade.Material.Define(st, path); sh = UsdShade.Shader.Define(st, path + "/s"); sh.CreateImplementationSourceAttr(UsdShade.Tokens.sourceAsset)
    sh.SetSourceAsset(Sdf.AssetPath("OmniPBR.mdl"), "mdl"); sh.SetSourceAssetSubIdentifier("OmniPBR", "mdl"); I = lambda k, t, v: sh.CreateInput(k, t).Set(v); T = Sdf.ValueTypeNames
    I("diffuse_color_constant", T.Color3f, Gf.Vec3f(*colour)); I("reflection_roughness_constant", T.Float, float(rough)); I("metallic_constant", T.Float, float(metal))
    if tint is not None:
        I("diffuse_tint", T.Color3f, Gf.Vec3f(*tint))
    if tex:
        I("diffuse_texture", T.Asset, Sdf.AssetPath(TEX + tex + "_albedo.png")); sh.GetInput("diffuse_texture").GetAttr().SetColorSpace("sRGB")
        if maps:
            I("reflectionroughness_texture", T.Asset, Sdf.AssetPath(TEX + tex + "_rough.png")); sh.GetInput("reflectionroughness_texture").GetAttr().SetColorSpace("raw"); I("reflection_roughness_texture_influence", T.Float, 1.)
            I("normalmap_texture", T.Asset, Sdf.AssetPath(TEX + tex + "_normal.png")); sh.GetInput("normalmap_texture").GetAttr().SetColorSpace("raw"); I("bump_factor", T.Float, float(bump))
    if project:
        I("project_uvw", T.Bool, True); I("world_or_object", T.Bool, project == "world"); I("texture_scale", T.Float2, Gf.Vec2f(*scale))
    for out in ("Surface", "Displacement", "Volume"):
        getattr(m, f"Create{out}Output")("mdl").ConnectToSource(sh.ConnectableAPI(), "out")
    return m


def bind(st, path, m):
    UsdShade.MaterialBindingAPI.Apply(st.GetPrimAtPath(path)).Bind(m)


def inset(poly, d):
    """A convex counter-clockwise polygon moved in by d on every edge."""
    P = np.asarray(poly, float); n = len(P); out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]; e0, e1 = (b - a) / np.linalg.norm(b - a), (c - b) / np.linalg.norm(c - b); n0, n1 = np.array([-e0[1], e0[0]]), np.array([-e1[1], e1[0]])
        out.append(tuple(map(float, np.linalg.solve(np.array([n0, n1]), [n0 @ a + d, n1 @ b + d]))))
    return out


def slab(c, size):
    """Layers of a box centred at c."""
    (x, y, z), (a, b, h) = c, size; return [(rect(x - a / 2, x + a / 2, y - b / 2, y + b / 2), z - h / 2), (rect(x - a / 2, x + a / 2, y - b / 2, y + b / 2), z + h / 2)]


def drawn(st, path, pieces, looks):
    """One mesh for the looks of a whole body: pieces = [(layers, colour, material name or None, uv)]. uv = tile size in metres, or (x0, y0, sx, sy) to stretch
    one image over that rectangle of the top. Materials are the prims at looks + name, which must be inside the same file."""
    pts, counts, idx, cols, st_, mats = [], [], [], [], [], {}
    for layers, colour, mat, uv in pieces:
        p, f = solid(layers); o = len(pts); pts += p; P = np.array(p)
        for x in f:
            mats.setdefault(mat, []).append(len(counts)); counts.append(len(x)); idx += [o + i for i in x]; cols.append(Gf.Vec3f(*colour)); q = P[x]; nrm = np.cross(q[1] - q[0], q[2] - q[0]); ax = int(np.argmax(np.abs(nrm))); i0, i1 = [k for k in range(3) if k != ax]
            st_ += [Gf.Vec2f(float((v[0] - uv[0]) / uv[2]), float((v[1] - uv[1]) / uv[3])) if isinstance(uv, tuple) else Gf.Vec2f(float(v[i0] / uv), float(v[i1] / uv)) for v in q]
    m = UsdGeom.Mesh.Define(st, path); m.CreatePointsAttr([Gf.Vec3f(*p) for p in pts]); m.CreateFaceVertexCountsAttr(counts); m.CreateFaceVertexIndicesAttr(idx); m.CreateSubdivisionSchemeAttr("none")
    UsdGeom.PrimvarsAPI(m).CreatePrimvar("displayColor", Sdf.ValueTypeNames.Color3fArray, UsdGeom.Tokens.uniform).Set(cols); UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying).Set(st_)
    a = np.array(pts); m.CreateExtentAttr([Gf.Vec3f(*map(float, a.min(0))), Gf.Vec3f(*map(float, a.max(0)))])
    for name, faces in mats.items():
        if name is not None:
            sub = UsdGeom.Subset.CreateGeomSubset(UsdGeom.Imageable(m), name, UsdGeom.Tokens.face, faces, UsdShade.Tokens.materialBind); sub.GetPrim().CreateRelationship("material:binding").SetTargets([Sdf.Path(looks + name)])
    return m


PART_VARIANTS = 8  # part_0.usda .. part_7.usda: four moulding tints, two label prints, small label offsets
TINTS = ((1, 1, 1), (.96, .96, .93), (1, .98, .94), (.93, .94, .96))


def part_file(path, k=0):
    """The part as its own file: the root prim is the body (origin: middle of the rectangle, on the bottom face); its physics material and looks are inside it."""
    st = new_stage(path, "/part"); root = st.GetDefaultPrim(); l, w, h = L.PART; body(root, L.PART_MASS, (0, 0, h / 2), sleeps=False); m = material(st, "/part/phys", FRICTION["abs"]); o = [tuple(map(float, p)) for p in L.outline()]
    prism(st, "/part/shell", [(o, 0.), (o, h)], m, show=False); LK = "/part/looks/"; UsdGeom.Scope.Define(st, "/part/looks"); b = .0006
    pbr(st, LK + "abs", "abs", tint=TINTS[k % 4], bump=.6); pbr(st, LK + "label", f"label{k // 4 % 2}", rough=.6 + .1 * (k // 4 % 2), maps=False); pbr(st, LK + "stripe", colour=(.85, .25, .1), rough=.45); surface(st, LK + "black", (.03, .03, .03))
    dx, dy = ((k * 3 % 5) - 2) * .0004, ((k % 3) - 1) * .0004  # the label is not stuck on in exactly the same place twice
    # looks: the shell with broken top and bottom edges, a label and stripe on the top, a connector on the short side opposite the cut corner
    drawn(st, "/part/look", [([(inset(o, b), 0.), (o, b), (o, h - b), (inset(o, b), h)], (.86, .87, .85), "abs", .08), (slab((-.006 + dx, -.002 + dy, h + .0001), (.030, .020, .0002)), (.95, .95, .93), "label", (-.021 + dx, -.012 + dy, .030, .020)),
                              (slab((-.006, -.0145, h + .00025), (.030, .003, .0002)), (.85, .25, .1), "stripe", .08), (slab((-l / 2 - .0001, 0, h / 2), (.0004, .016, .008)), (.08, .08, .09), "black", .08)], LK)
    st.GetRootLayer().Save(); return st


def tray_file(path):
    st = new_stage(path, "/tray"); root = st.GetDefaultPrim(); body(root, L.TRAY_MASS, (0, 0, L.TRAY[2] * .4)); m = material(st, "/tray/phys", FRICTION["tray"]); sh = tray_shapes()
    for name, layers in sh:
        prism(st, f"/tray/{name}", layers, m, show=False)
    LK = "/tray/looks/"; UsdGeom.Scope.Define(st, "/tray/looks"); pbr(st, LK + "tray", "tray", bump=1.); pbr(st, LK + "white", colour=(.92, .92, .92), rough=.5)
    # looks: the same pieces as one mesh, and a white index mark on the leading (-x) end
    drawn(st, "/tray/look", [(l_, (.06, .06, .065), "tray", .10) for _, l_ in sh] + [(slab((-L.TRAY[0] / 2 + .008, 0, L.TRAY[2] + .0001), (.006, .030, .0002)), (.95, .95, .95), "white", .08)], LK)
    st.GetRootLayer().Save(); return st


ARM_X, ARM_Y, ARM_H = (-.45, .45), -.45, .55  # where the two arms hang: x of each, y, height of their bases above the infeed belt
CAM = dict(infeed=dict(x=-1.25, y=L.INFEED_Y, z=L.INFEED_Z + .90), tray=dict(x=1.25, y=L.TRAY_Y, z=L.TRAY_BELT_Z + .90), packed=dict(x=-.84, y=L.TRAY_Y, z=L.TRAY_BELT_Z + .90))  # overhead cameras, looking straight down
BAR = 60000.  # station bar lights


def dress(st):
    """Everything that is only seen: frames, legs, rollers, gantry, camera stations with their bar lights, guarding, cabinet, floor lines, walls, hall lights."""
    LK = "/World/looks/"; UsdGeom.Scope.Define(st, "/World/looks"); UsdGeom.Xform.Define(st, "/World/dress")
    # the frames are not fully metallic: a pure metal shows only its surroundings, and goes dark in a plain hall
    alu = pbr(st, LK + "alu", "alu", metal=.45, project="world", scale=(3., 3.)); steel = surface(st, LK + "steel", (.30, .31, .33), .45, .9); conc = pbr(st, LK + "concrete", "concrete", project="world", scale=(1., 1.))
    yellow = surface(st, LK + "yellow", (.95, .75, .05), .6); blue = surface(st, LK + "blue", (.08, .22, .5), .4, .3); wall = surface(st, LK + "wall", (.82, .83, .84), .9); cab = surface(st, LK + "cabinet", (.70, .71, .72), .5, .2); black = surface(st, LK + "black", (.03, .03, .03), .5)

    def B(name, c, size, m):
        box(st, f"/World/dress/{name}", c, size); bind(st, f"/World/dress/{name}", m)

    def cyl(name, c, r, h, axis, m):
        b = UsdGeom.Cylinder.Define(st, f"/World/dress/{name}"); b.CreateRadiusAttr(float(r)); b.CreateHeightAttr(float(h)); b.CreateAxisAttr(axis); b.AddTranslateOp().Set(Gf.Vec3d(*map(float, c)))
        e = [r, r, r]; e["XYZ".index(axis)] = h / 2; b.CreateExtentAttr([Gf.Vec3f(*[-float(v) for v in e]), Gf.Vec3f(*map(float, e))]); bind(st, f"/World/dress/{name}", m)

    bind(st, "/World/floor", conc)
    for p in ("/World/infeed/guard0", "/World/infeed/guard1", "/World/trayline/rail0", "/World/trayline/rail1"):
        bind(st, p, alu)
    for k in ("a", "b", "c", "d", "floor"):
        bind(st, f"/World/bin/{k}", blue)
    for name, (x0, x1), y, w, z, tex, period in (("infeed", L.BELT_X, L.INFEED_Y, L.INFEED_W, L.INFEED_Z, "belt_green", 1.9), ("tray", L.TRAY_X, L.TRAY_Y, L.TRAY_BELT_W, L.TRAY_BELT_Z, "belt_grey", 1.6)):
        xm, xl = (x0 + x1) / 2, x1 - x0; legs = list(np.arange(x0 + .25, x1 - .1, .85))
        for i, e in enumerate((-1, 1)):
            B(f"{name}_side{i}", (xm, y + e * (w / 2 + .02), z - .07), (xl + .06, .016, .10), alu)
            for j, x in enumerate(legs):
                B(f"{name}_leg{i}_{j}", (x, y + e * (w / 2 + .02), (z - .12) / 2), (.045, .045, z - .12), alu); B(f"{name}_foot{i}_{j}", (x, y + e * (w / 2 + .02), .006), (.10, .08, .012), steel)
        for j, x in enumerate(legs):
            B(f"{name}_tie{j}", (x, y, z - .30), (.03, w + .04, .03), alu)
        for i, x in enumerate((x0, x1)):
            cyl(f"{name}_roller{i}", (x, y, z - .03), .029, w, "Y", steel)
        B(f"{name}_bed", (xm, y, z - .035), (xl, w - .004, .028), black); B(f"{name}_drive", (x1 - .05 if name == "infeed" else x0 + .05, y - (w / 2 + .11), z - .08), (.16, .14, .12), blue)
        # the belt's visible top: one textured sheet just above the collider. It does not travel; the belt's motion shows in what it carries
        zt = z + .0002; m = UsdGeom.Mesh.Define(st, f"/World/dress/top_{name}"); m.CreatePointsAttr([Gf.Vec3f(x0, y - w / 2, zt), Gf.Vec3f(x1, y - w / 2, zt), Gf.Vec3f(x1, y + w / 2, zt), Gf.Vec3f(x0, y + w / 2, zt)]); m.CreateFaceVertexCountsAttr([4]); m.CreateFaceVertexIndicesAttr([0, 1, 2, 3])
        m.CreateSubdivisionSchemeAttr("none"); m.CreateExtentAttr([Gf.Vec3f(x0, y - w / 2, zt), Gf.Vec3f(x1, y + w / 2, zt)])
        UsdGeom.PrimvarsAPI(m).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying).Set([Gf.Vec2f(x0 / period, 0), Gf.Vec2f(x1 / period, 0), Gf.Vec2f(x1 / period, 1), Gf.Vec2f(x0 / period, 1)]); bind(st, f"/World/dress/top_{name}", pbr(st, LK + tex, tex, bump=1.))
    for name, x, y, w, z, h in (("in", L.BELT_X[0] + .13, L.INFEED_Y, L.INFEED_W, L.INFEED_Z, .16), ("tray_in", L.TRAY_X[1] - .12, L.TRAY_Y, L.TRAY_BELT_W, L.TRAY_BELT_Z, .16), ("tray_out", L.TRAY_X[0] + .13, L.TRAY_Y, L.TRAY_BELT_W, L.TRAY_BELT_Z, .16)):  # tunnels where parts and trays enter and leave
        B(f"hood_{name}_top", (x, y, z + h), (.30, w + .09, .006), steel)
        for i, e in enumerate((-1, 1)):
            B(f"hood_{name}_s{i}", (x, y + e * (w / 2 + .042), z + h / 2 - .02), (.30, .006, h + .04), steel)
    zb = L.INFEED_Z + ARM_H; y = ARM_Y  # gantry: two portals carrying one beam, the arms hang from plates under it
    B("beam", (0, y, zb + .075), (3.3, .16, .12), alu); B("beam2", (0, y - .55, zb + .075), (3.3, .10, .10), alu)
    for i, x in enumerate((-1.6, 1.6)):
        for j, yy in enumerate((y, y - .55)):
            B(f"post{i}{j}", (x, yy, (zb + .135) / 2), (.10, .10, zb + .135), alu); B(f"postfoot{i}{j}", (x, yy, .008), (.22, .22, .016), steel)
        B(f"portal{i}", (x, y - .275, zb + .075), (.10, .65, .12), alu)
    for i, x in enumerate(ARM_X):
        B(f"plate{i}", (x, y, zb + .0075), (.20, .20, .015), steel); B(f"duct{i}", (x, y - .11, zb + .05), (.06, .04, .06), black)
    for k, c in CAM.items():  # sensor stations: camera housing and two light bars on a post
        B(f"cam_{k}_body", (c["x"], c["y"], c["z"] + .045), (.05, .05, .07), black); B(f"cam_{k}_boom", (c["x"], c["y"] - .30, c["z"] + .09), (.04, .64, .04), alu)
        B(f"cam_{k}_post", (c["x"], c["y"] - .62 if k == "infeed" else c["y"] - .40, (c["z"] + .11) / 2), (.05, .05, c["z"] + .11), alu)
        for i, e in enumerate((-1, 1)):
            B(f"cam_{k}_bar{i}", (c["x"] + e * .22, c["y"], c["z"] - .25), (.03, .30, .03), black)
            l = UsdLux.RectLight.Define(st, f"/World/dress/cam_{k}_light{i}"); l.CreateIntensityAttr(BAR); l.CreateWidthAttr(.026); l.CreateHeightAttr(.29); l.CreateColorAttr(Gf.Vec3f(1., .98, .95)); l.AddTranslateOp().Set(Gf.Vec3d(c["x"] + e * .22, c["y"], c["z"] - .267)); l.AddRotateYOp().Set(e * 14.)
    for j, z in enumerate((.25, .75, 1.25, 1.75, 1.99)):  # rail guarding on the far side and the ends
        B(f"rail_back{j}", (0, -1.25, z), (4.6, .025, .025), yellow)
        for i, x in enumerate((-2.3, 2.3)):
            B(f"rail_end{i}{j}", (x, -.35, z), (.025, 1.8, .025), yellow)
    for i, (x, yy) in enumerate(((-2.3, -1.25), (0, -1.25), (2.3, -1.25), (-2.3, .55), (2.3, .55))):
        B(f"guardpost{i}", (x, yy, 1.0), (.05, .05, 2.0), yellow)
    B("cabinet", (-2.75, -.9, .9), (.6, .45, 1.8), cab); B("cabinet_door", (-2.75, -.672, .95), (.5, .004, 1.5), surface(st, LK + "door", (.62, .63, .64), .4, .3))
    for i, col in enumerate(((.9, .05, .05), (.95, .7, .05), (.1, .9, .2))):
        cyl(f"stack{i}", (-2.75, -.9, 1.84 + .06 * i), .025, .055, "Z", surface(st, LK + f"stack{i}", col, .3, 0., tuple(v * (6. if i == 2 else .15) for v in col)))
    for i, (c, s_) in enumerate((((0, 1.0, .001), (5.4, .08, .002)), ((0, -1.6, .001), (5.4, .08, .002)), ((-2.7, -.3, .001), (.08, 2.68, .002)), ((2.7, -.3, .001), (.08, 2.68, .002)))):
        B(f"line{i}", c, s_, yellow)
    B("wall", (0, -3.6, 3.), (30, .1, 6.), wall); B("wall2", (-9., 0, 2.5), (.1, 30, 5.), wall)
    d = UsdLux.DomeLight.Define(st, "/World/dress/dome"); d.CreateIntensityAttr(500.); d.CreateColorAttr(Gf.Vec3f(.92, .95, 1.))  # soft sky fill and four high bays
    for i, (x, yy) in enumerate(((-1.6, .6), (1.6, .6), (-1.6, -1.2), (1.6, -1.2))):
        l = UsdLux.RectLight.Define(st, f"/World/dress/bay{i}"); l.CreateIntensityAttr(9000.); l.CreateWidthAttr(1.2); l.CreateHeightAttr(.3); l.CreateColorAttr(Gf.Vec3f(1., .97, .92)); l.AddTranslateOp().Set(Gf.Vec3d(x, yy, 4.2))


def cell_file(path, extra_belt=None):
    """The fixed scene: floor, both belts with their edge strips and guide rails, the return bin, lights. Root prim /World, where the module puts props."""
    st = new_stage(path, "/World"); m = {k: material(st, f"/World/phys/{k}", v) for k, v in FRICTION.items()}
    box(st, "/World/floor", (0, 0, -.05), (30, 30, .1), m["floor"], colour=(.42, .43, .45))
    x0, x1 = L.BELT_X; xm, xl = (x0 + x1) / 2, x1 - x0
    box(st, "/World/infeed/belt", (xm, L.INFEED_Y, L.INFEED_Z - .01), (xl, L.INFEED_W, .02), m["belt"], colour=(.07, .25, .12), belt=(L.INFEED_V, 0, 0))
    for i, e in enumerate((-1, 1)):
        box(st, f"/World/infeed/guard{i}", (xm, L.INFEED_Y + e * (L.INFEED_W / 2 + .006), L.INFEED_Z - .0135), (xl, .012, .033), m["rail"], colour=(.72, .73, .75))  # edge strip 3 mm proud
    tx0, tx1 = L.TRAY_X; box(st, "/World/trayline/belt", ((tx0 + tx1) / 2, L.TRAY_Y, L.TRAY_BELT_Z - .01), (tx1 - tx0, L.TRAY_BELT_W, .02), m["belt"], colour=(.07, .08, .10), belt=(-L.TRAY_V, 0, 0))
    for i, e in enumerate((-1, 1)):  # guide rails: the tray runs in a channel 4 mm wider than itself
        box(st, f"/World/trayline/rail{i}", ((tx0 + tx1) / 2, L.TRAY_Y + e * (L.TRAY[1] / 2 + .002 + .006), L.TRAY_BELT_Z + .009), (tx1 - tx0, .012, .018), m["rail"], colour=(.72, .73, .75))
    bx = x1 + .22  # return bin under the end of the infeed belt
    for k, c, z in (("floor", (bx, L.INFEED_Y, .27), (.40, .44, .12)), ("a", (bx, L.INFEED_Y - .22, .50), (.40, .01, .36)), ("b", (bx, L.INFEED_Y + .22, .50), (.40, .01, .36)), ("c", (bx + .20, L.INFEED_Y, .58), (.01, .44, .52)), ("d", (bx - .20, L.INFEED_Y, .44), (.01, .44, .24))):
        box(st, f"/World/bin/{k}", c, z, m["steel"], colour=(.2, .32, .5))
    if extra_belt:  # trial only: a third belt, on the floor side of the cell
        (cx, cy, cz), (lx, wy), v = extra_belt; box(st, "/World/trial/belt", (cx, cy, cz - .01), (lx, wy, .02), m["belt"], colour=(.3, .1, .1), belt=v)
        box(st, "/World/trial/plate", (cx - lx / 2 - .3, cy, cz - .01), (.5, wy, .02), m["steel"], colour=(.6, .6, .62))  # a still plate
        box(st, "/World/trial/plate2", (cx + lx / 2 + .35, cy, cz - .01), (.7, wy, .02), m["steel"], colour=(.6, .6, .62))  # and one at the far end, level with the belt: what leaves the belt slides to a stop on it
        for i, x in enumerate(ARM_X):  # a still table within reach of each arm, top at 0.80 m
            box(st, f"/World/trial/table{i}", (x, -.82, .40), (.60, .36, .80), m["steel"], colour=(.5, .5, .52))
    dress(st)
    st.GetRootLayer().Save(); return st


def hinged_file(path, n=3, slab=(.10, .16, .006), mass=.05):
    """Trial item for jointed things on a belt: n thin slabs side by side, joined by hinges with a soft spring. Root prim is an articulation."""
    st = new_stage(path, "/item"); root = st.GetDefaultPrim(); UsdPhysics.ArticulationRootAPI.Apply(root); m = material(st, "/item/phys", .45); lx, wy, h = slab; prev = None
    for i in range(n):
        p = UsdGeom.Xform.Define(st, f"/item/slab{i}"); p.AddTranslateOp().Set(Gf.Vec3d((i - (n - 1) / 2) * (lx + .004), 0, 0)); body(p.GetPrim(), mass / n, (0, 0, h / 2))
        prism(st, f"/item/slab{i}/shape", [(rect(-lx / 2, lx / 2, -wy / 2, wy / 2), 0.), (rect(-lx / 2, lx / 2, -wy / 2, wy / 2), h)], m, colour=(.8, .7, .5))
        if prev is not None:
            j = UsdPhysics.RevoluteJoint.Define(st, f"/item/hinge{i}"); j.CreateBody0Rel().SetTargets([prev.GetPath()]); j.CreateBody1Rel().SetTargets([p.GetPath()]); j.CreateAxisAttr("Y")
            j.CreateLocalPos0Attr(Gf.Vec3f(lx / 2 + .002, 0, h / 2)); j.CreateLocalPos1Attr(Gf.Vec3f(-lx / 2 - .002, 0, h / 2)); j.CreateLowerLimitAttr(-60.); j.CreateUpperLimitAttr(60.)
            d = UsdPhysics.DriveAPI.Apply(j.GetPrim(), "angular"); d.CreateStiffnessAttr(.02); d.CreateDampingAttr(.002); d.CreateTargetPositionAttr(0.)
        prev = p.GetPrim()
    st.GetRootLayer().Save(); return st
