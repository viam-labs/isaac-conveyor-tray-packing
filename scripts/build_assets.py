"""Write the cell's USD files into assets/. usage: python scripts/build_assets.py [--trial]"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cell import layout as L, usd

ap = argparse.ArgumentParser(); ap.add_argument("--trial", action="store_true", help="add the third belt and the hinged test item used in the module trials"); ap.add_argument("--out", default="assets"); a = ap.parse_args()
out = Path(a.out); out.mkdir(exist_ok=True)
[usd.part_file(out / f"part_{k}.usda", k) for k in range(usd.PART_VARIANTS)]; usd.tray_file(out / "tray.usda")
usd.cell_file(out / "cell.usda", extra_belt=((0., 1.2, .758), (4.0, .39), (.75, 0, 0)) if a.trial else None)
if a.trial:
    usd.hinged_file(out / "hinged.usda")
print("wrote", sorted(p.name for p in out.iterdir()))
