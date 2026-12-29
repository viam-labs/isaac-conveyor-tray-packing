"""Checks that need no simulator: the built files are self-contained and the tray and part agree. Run: python -m pytest tests (after scripts/build_assets.py)."""
import math
import subprocess
import sys
from pathlib import Path

import pytest
from pxr import Sdf, Usd, UsdShade

ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from cell import layout as L, usd


@pytest.fixture(scope="module")
def assets(tmp_path_factory):
    out = tmp_path_factory.mktemp("assets"); subprocess.run([sys.executable, str(ROOT / "scripts/build_assets.py"), "--out", str(out)], check=True); return out


def files(assets):
    return sorted(assets.glob("*.usda"))


def test_expected_files(assets):
    assert [p.name for p in files(assets)] == ["cell.usda"] + [f"part_{k}.usda" for k in range(usd.PART_VARIANTS)] + ["tray.usda"]


def test_nothing_points_outside_its_file(assets):
    """A part or tray is referenced under a new path by the simulator: every relationship must stay inside the file's own root, and every file path must be relative."""
    for f in files(assets):
        st = Usd.Stage.Open(str(f)); root = st.GetDefaultPrim().GetPath()
        for prim in st.Traverse():
            for rel in prim.GetRelationships():
                for t in rel.GetTargets():
                    assert t.HasPrefix(root), f"{f.name}: {prim.GetPath()}.{rel.GetName()} -> {t}"
            for attr in prim.GetAttributes():
                v = attr.Get()
                if isinstance(v, Sdf.AssetPath) and v.path and not v.path.endswith(".mdl"):
                    assert v.path.startswith("./tex/"), f"{f.name}: {attr.GetPath()} = {v.path}"
        text = f.read_text(); assert "/home/" not in text and "/opt/" not in text and "omniverse://" not in text and "nvidia" not in text.lower()


def test_bodies_carry_their_own_friction(assets):
    for name, mu in (("part_0.usda", usd.FRICTION["abs"]), ("tray.usda", usd.FRICTION["tray"])):
        st = Usd.Stage.Open(str(assets / name)); root = st.GetDefaultPrim(); assert root.HasAPI("PhysicsRigidBodyAPI") or "PhysicsRigidBodyAPI" in root.GetAppliedSchemas()
        n = 0
        for prim in st.Traverse():
            if "PhysicsCollisionAPI" in prim.GetAppliedSchemas():
                m, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial("physics"); assert m and m.GetPrim().GetAttribute("physics:dynamicFriction").Get() == pytest.approx(mu); n += 1
                assert prim.GetAttribute("physxCollision:contactOffset").Get() == pytest.approx(.0005)
        assert n >= 1


def test_belts_have_surface_velocity(assets):
    st = Usd.Stage.Open(str(assets / "cell.usda"))
    for path, v in (("/World/infeed/belt", L.INFEED_V), ("/World/trayline/belt", -L.TRAY_V)):
        p = st.GetPrimAtPath(path); assert p.GetAttribute("physics:kinematicEnabled").Get() is True and p.GetAttribute("physxSurfaceVelocity:surfaceVelocity").Get()[0] == pytest.approx(v)


def test_pocket_fits_the_part_one_way_only():
    """On paper: the part's outline fits the pocket with the clearance when it is the right way round, and overlaps the key in the other three."""
    c = L.CLEAR; pl, pw = L.PART[0] / 2 + c, L.PART[1] / 2 + c; leg = L.CUT + 2 * c - c * math.sqrt(2)
    inside = lambda x, y: abs(x) <= pl + 1e-9 and abs(y) <= pw + 1e-9 and (x + y) <= pl + pw - leg + 1e-9  # pocket with its corner key at +x +y
    for turn, fits in ((0, True), (1, False), (2, False), (3, False)):
        a = turn * math.pi / 2; pts = [(x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)) for x, y in L.outline()]
        assert all(inside(x, y) for x, y in pts) is fits


def test_pool_matches_the_feed():
    from cell import pool
    trays_on_belt = (pool.TRAY_FEED_X - pool.EXIT_X) / L.TRAY_V / pool.TRAY_PERIOD_S; parts_on_belt = (L.BELT_X[1] - pool.FEED_X) / L.INFEED_V * pool.PARTS_PER_MIN / 60
    assert trays_on_belt + 1 <= pool.N_TRAYS and parts_on_belt + 8 * 8 + 2 + 4 <= pool.N_PARTS
