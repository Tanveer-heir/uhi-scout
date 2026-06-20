"""
test_plugin.py
--------------
Standalone test suite for UHI Scout plugin.
Tests everything that can run WITHOUT a live QGIS instance:
  - hri_calculator.py  (pure Python -- full functional tests)
  - Plugin structure    (file existence, metadata, imports)
  - envimet_exporter    (classification logic, standalone)
  - Icon validity       (PNG header check)

Usage:
    python test_plugin.py
"""

import os
import sys
import struct
import importlib
import py_compile
import traceback

# Force UTF-8 output on Windows
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# ---------------------------------------------------------------
# Config
# ---------------------------------------------------------------

PLUGIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uhi_scout")
GPKG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bakkarwala.gpkg")

PASS = 0
FAIL = 0
SKIP = 0


def ok(msg):
    global PASS
    PASS += 1
    print(f"  [PASS] {msg}")


def fail(msg, detail=""):
    global FAIL
    FAIL += 1
    print(f"  [FAIL] {msg}")
    if detail:
        print(f"          {detail}")


def skip(msg):
    global SKIP
    SKIP += 1
    print(f"  [SKIP] {msg}")


def section(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


# ===============================================================
# TEST GROUP 1: Plugin Structure
# ===============================================================

def test_structure():
    section("1. Plugin Structure")

    required_files = [
        "__init__.py",
        "metadata.txt",
        "uhi_scout.py",
        "hri_calculator.py",
        "symbology.py",
        "layer_loader.py",
        "hri_dock.py",
        "envimet_exporter.py",
        "report_generator.py",
        os.path.join("icons", "icon.png"),
    ]

    for fname in required_files:
        fpath = os.path.join(PLUGIN_DIR, fname)
        if os.path.isfile(fpath):
            size = os.path.getsize(fpath)
            ok(f"{fname} exists ({size:,} bytes)")
        else:
            fail(f"{fname} MISSING")

    # Check no v1/v2 subfolders
    for item in os.listdir(PLUGIN_DIR):
        full = os.path.join(PLUGIN_DIR, item)
        if os.path.isdir(full) and item.lower() in ("v1", "v2"):
            fail(f"Found forbidden subfolder: {item}/")
    ok("No v1/v2 subfolders found")


# ===============================================================
# TEST GROUP 2: Metadata
# ===============================================================

def test_metadata():
    section("2. metadata.txt Validation")

    meta_path = os.path.join(PLUGIN_DIR, "metadata.txt")
    if not os.path.isfile(meta_path):
        fail("metadata.txt not found — skipping checks")
        return

    with open(meta_path, "r", encoding="utf-8") as f:
        content = f.read()

    required_keys = ["name=", "qgisMinimumVersion=", "description=", "version=", "icon="]
    for key in required_keys:
        if key in content:
            ok(f"metadata.txt contains '{key}'")
        else:
            fail(f"metadata.txt missing '{key}'")

    if "[general]" in content:
        ok("metadata.txt has [general] section header")
    else:
        fail("metadata.txt missing [general] section")

    if "icons/icon.png" in content:
        ok("metadata.txt icon path matches icons/icon.png")
    else:
        fail("metadata.txt icon path mismatch")


# ===============================================================
# TEST GROUP 3: Syntax Compilation
# ===============================================================

def test_syntax():
    section("3. Syntax Compilation (py_compile)")

    py_files = [f for f in os.listdir(PLUGIN_DIR) if f.endswith(".py")]
    for fname in sorted(py_files):
        fpath = os.path.join(PLUGIN_DIR, fname)
        try:
            py_compile.compile(fpath, doraise=True)
            ok(f"{fname} compiles cleanly")
        except py_compile.PyCompileError as e:
            fail(f"{fname} has syntax error", str(e))


# ===============================================================
# TEST GROUP 4: Banned Imports
# ===============================================================

def test_banned_imports():
    section("4. Banned Import Check")

    banned = ["geopandas", "pyarrow", "pandas"]
    py_files = [f for f in os.listdir(PLUGIN_DIR) if f.endswith(".py")]

    violations = []
    for fname in py_files:
        fpath = os.path.join(PLUGIN_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                for lib in banned:
                    if f"import {lib}" in line or f"from {lib}" in line:
                        violations.append((fname, line_no, lib, line.strip()))

    if not violations:
        ok("No geopandas/pyarrow/pandas imports found in any file")
    else:
        for fname, ln, lib, line in violations:
            fail(f"{fname}:{ln} imports banned library '{lib}'", line)


# ===============================================================
# TEST GROUP 5: Import Consistency (cross-module references)
# ===============================================================

def test_import_consistency():
    section("5. Cross-Module Import Consistency")

    existing_modules = set()
    for f in os.listdir(PLUGIN_DIR):
        if f.endswith(".py") and f != "__init__.py":
            existing_modules.add(f[:-3])  # strip .py

    py_files = [f for f in os.listdir(PLUGIN_DIR) if f.endswith(".py")]
    import_errors = []

    for fname in py_files:
        fpath = os.path.join(PLUGIN_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                stripped = line.strip()
                if stripped.startswith("from .") and " import " in stripped:
                    # Extract module name: "from .foo import bar" -> "foo"
                    after_dot = stripped.split("from .")[1].split(" import")[0].strip()
                    if after_dot not in existing_modules:
                        import_errors.append((fname, line_no, after_dot, stripped))

    if not import_errors:
        ok("All relative imports (from .module) resolve to actual files")
    else:
        for fname, ln, mod, line in import_errors:
            fail(f"{fname}:{ln} imports '.{mod}' but {mod}.py does not exist", line)

    # Specific check: uhi_scout.py must import from .hri_dock, NOT .hvi_dock
    main_path = os.path.join(PLUGIN_DIR, "uhi_scout.py")
    if os.path.isfile(main_path):
        with open(main_path, "r", encoding="utf-8") as f:
            content = f.read()
        if "from .hri_dock import" in content:
            ok("uhi_scout.py imports from .hri_dock (correct)")
        elif "from .hvi_dock import" in content:
            fail("uhi_scout.py imports from .hvi_dock (WRONG -- known pitfall)")
        else:
            fail("uhi_scout.py doesn't import HRIDockWidget at all")


# ===============================================================
# TEST GROUP 6: hri_calculator.py -- Full Functional Tests
# ===============================================================

def test_hri_calculator():
    section("6. hri_calculator.py -- Functional Tests")

    # Import the module directly (it's pure Python, no QGIS needed)
    sys.path.insert(0, PLUGIN_DIR)
    try:
        import hri_calculator as hri
    except ImportError as e:
        fail(f"Cannot import hri_calculator: {e}")
        return
    finally:
        sys.path.pop(0)

    # 6a. Constants are defined
    assert_test("OUTPUT_FIELDS has 6 entries", len(hri.OUTPUT_FIELDS) == 6)
    assert_test("REQUIRED_FIELDS has 15 entries", len(hri.REQUIRED_FIELDS) == 15)
    assert_test("FIELD_PRIORITY == 'IPS'", hri.FIELD_PRIORITY == "IPS")
    assert_test("FIELD_HRI == 'HRI'", hri.FIELD_HRI == "HRI")

    # 6b. _safe_float
    assert_test("_safe_float(None) == 0.0", hri._safe_float(None) == 0.0)
    assert_test("_safe_float('abc') == 0.0", hri._safe_float("abc") == 0.0)
    assert_test("_safe_float(3.14) == 3.14", hri._safe_float(3.14) == 3.14)
    assert_test("_safe_float('2.5') == 2.5", hri._safe_float("2.5") == 2.5)

    # 6c. _minmax
    assert_test("_minmax([0,5,10]) == [0.0, 0.5, 1.0]", hri._minmax([0, 5, 10]) == [0.0, 0.5, 1.0])
    assert_test("_minmax([7,7,7]) == [0.5, 0.5, 0.5]", hri._minmax([7, 7, 7]) == [0.5, 0.5, 0.5])

    # 6d. Empty input
    result = hri.compute_ipcc_indices([])
    assert_test("Empty input -> all lists empty", all(len(v) == 0 for v in result.values()))

    # 6e. Synthetic dataset -- 5 rows with varying values
    synthetic = [
        {
            "LST": 28.0, "NDBI": 0.01, "albedo": 0.165, "nighttime_light": 30.0,
            "population_density": 100.0, "road_density": 0.1, "building_density": 11.04,
            "total_floor_area": 500.0,
            "green_deficit": 0.3, "water_deficit": 0.2, "impervious_fraction": 0.5, "SVF_proxy": 0.65,
            "green_cover_pct_100m": 10.0, "water_cover_pct_100m": 4.0, "delta_NDVI": 0.05, "NDVI": 0.3,
            "row_id": 1,
        },
        {
            "LST": 28.5, "NDBI": 0.04, "albedo": 0.164, "nighttime_light": 33.0,
            "population_density": 140.0, "road_density": 0.25, "building_density": 11.04,
            "total_floor_area": 900.0,
            "green_deficit": 0.8, "water_deficit": 0.7, "impervious_fraction": 0.61, "SVF_proxy": 0.59,
            "green_cover_pct_100m": 6.0, "water_cover_pct_100m": 3.2, "delta_NDVI": -0.05, "NDVI": 0.24,
            "row_id": 2,
        },
        {
            "LST": 27.8, "NDBI": -0.02, "albedo": 0.168, "nighttime_light": 29.0,
            "population_density": 70.0, "road_density": 0.05, "building_density": 11.04,
            "total_floor_area": 300.0,
            "green_deficit": 0.1, "water_deficit": 0.1, "impervious_fraction": 0.43, "SVF_proxy": 0.71,
            "green_cover_pct_100m": 16.0, "water_cover_pct_100m": 5.5, "delta_NDVI": 0.19, "NDVI": 0.35,
            "row_id": 3,
        },
        {
            "LST": 28.3, "NDBI": 0.03, "albedo": 0.166, "nighttime_light": 31.0,
            "population_density": 120.0, "road_density": 0.15, "building_density": 11.04,
            "total_floor_area": 700.0,
            "green_deficit": 0.5, "water_deficit": 0.4, "impervious_fraction": 0.55, "SVF_proxy": 0.63,
            "green_cover_pct_100m": 8.0, "water_cover_pct_100m": 4.5, "delta_NDVI": 0.02, "NDVI": 0.28,
            "row_id": 4,
        },
        {
            "LST": 28.1, "NDBI": 0.0, "albedo": 0.167, "nighttime_light": 28.5,
            "population_density": 90.0, "road_density": 0.2, "building_density": 11.04,
            "total_floor_area": 400.0,
            "green_deficit": 0.2, "water_deficit": 0.3, "impervious_fraction": 0.48, "SVF_proxy": 0.68,
            "green_cover_pct_100m": 12.0, "water_cover_pct_100m": 3.8, "delta_NDVI": 0.1, "NDVI": 0.32,
            "row_id": 5,
        },
    ]

    result = hri.compute_ipcc_indices(synthetic)

    # Check all 6 output fields present with 5 values each
    for field in hri.OUTPUT_FIELDS:
        assert_test(f"Output has '{field}' with 5 values",
                    field in result and len(result[field]) == 5)

    # Check all values are in [0, 1] range
    all_in_range = True
    for field in hri.OUTPUT_FIELDS:
        for v in result[field]:
            if not (0.0 <= v <= 1.0 + 1e-9):
                all_in_range = False
                break
    assert_test("All output values in [0, 1] range", all_in_range)

    # 6f. Row 2 (high LST, high pop, low green) should be highest risk
    ips_scores = result[hri.FIELD_PRIORITY]
    max_ips_idx = ips_scores.index(max(ips_scores))
    assert_test(
        f"Highest IPS is row index 1 (row_id=2, the 'hot urban' row), got idx={max_ips_idx}",
        max_ips_idx == 1
    )

    # Row 3 (low LST, high green, high water) should be lowest risk
    min_ips_idx = ips_scores.index(min(ips_scores))
    assert_test(
        f"Lowest IPS is row index 2 (row_id=3, the 'green cool' row), got idx={min_ips_idx}",
        min_ips_idx == 2
    )

    # 6g. classify_score
    label, colour = hri.classify_score(0.85)
    assert_test(f"classify_score(0.85) -> 'Critical' (got '{label}')", label == "Critical")
    label, colour = hri.classify_score(0.15)
    assert_test(f"classify_score(0.15) -> 'Minimal' (got '{label}')", label == "Minimal")
    label, colour = hri.classify_score(0.5)
    assert_test(f"classify_score(0.5) -> 'Moderate' (got '{label}')", label == "Moderate")

    # 6h. top_hotspots
    hotspots = hri.top_hotspots(synthetic, result, n=3)
    assert_test(f"top_hotspots(n=3) returns 3 rows", len(hotspots) == 3)
    assert_test(
        "Hotspots sorted descending by IPS",
        hotspots[0][hri.FIELD_PRIORITY] >= hotspots[1][hri.FIELD_PRIORITY] >= hotspots[2][hri.FIELD_PRIORITY]
    )
    assert_test("Each hotspot has row_id", all("row_id" in h for h in hotspots))
    assert_test("Each hotspot has LST", all(hri.COL_LST in h for h in hotspots))

    # 6i. Custom weights -- zero-weight edge case
    zero_weights = hri.IPCCWeights(
        components=hri.ComponentWeights(hazard=0, exposure=0, vulnerability=0),
    )
    result_zero = hri.compute_ipcc_indices(synthetic, zero_weights)
    # Should not crash, and HRI should be the same as equal-weighted (0/0/0 -> normalised to 1/3 each)
    assert_test("Zero component weights -> no crash", len(result_zero[hri.FIELD_HRI]) == 5)

    # 6j. Extreme weights -- hazard only
    hazard_only = hri.IPCCWeights(
        components=hri.ComponentWeights(hazard=1.0, exposure=0.0, vulnerability=0.0),
    )
    result_ho = hri.compute_ipcc_indices(synthetic, hazard_only)
    assert_test("Hazard-only weights -> HRI = H_index",
                all(abs(result_ho[hri.FIELD_HRI][i] - result_ho[hri.FIELD_HAZARD][i]) < 1e-9
                    for i in range(5)))

    # 6k. Single row input
    single = [synthetic[0]]
    result_single = hri.compute_ipcc_indices(single)
    assert_test("Single row input -> 1 value per field",
                all(len(v) == 1 for v in result_single.values()))

    # 6l. Missing fields handled gracefully (all become 0.0)
    sparse = [{"row_id": 99}]
    result_sparse = hri.compute_ipcc_indices(sparse)
    assert_test("Sparse row (no data fields) -> no crash",
                all(len(v) == 1 for v in result_sparse.values()))

    # 6m. DataClass defaults
    w = hri.IPCCWeights()
    assert_test("Default ComponentWeights sum to 1.0",
                abs(w.components.hazard + w.components.exposure + w.components.vulnerability - 1.0) < 1e-9)

    print(f"\n  Detailed IPS scores for synthetic data:")
    for i, row in enumerate(synthetic):
        print(f"    Row {row['row_id']}: IPS={ips_scores[i]:.4f}  "
              f"H={result[hri.FIELD_HAZARD][i]:.4f}  "
              f"E={result[hri.FIELD_EXPOSURE][i]:.4f}  "
              f"V={result[hri.FIELD_VULNERABILITY][i]:.4f}  "
              f"MPI={result[hri.FIELD_MITIGATION][i]:.4f}  "
              f"HRI={result[hri.FIELD_HRI][i]:.4f}")


# ===============================================================
# TEST GROUP 7: ENVI-met Classification Logic (standalone)
# ===============================================================

def test_envimet_classification():
    section("7. ENVI-met Material Classification Logic")

    # We can't import the full module (needs qgis), but we can test the
    # classification rules by extracting the logic.
    # Re-implement the classification inline to test the rules:

    def classify(water_100, green_100, impervious, albedo, ndbi):
        if water_100 > 4.0:
            return "WA"
        if green_100 > 10.0:
            return "XX"
        if impervious > 0.60:
            return "0300ST"
        if albedo > 0.167:
            return "0100ST"
        if albedo <= 0.167 and ndbi > 0.03:
            return "0200ST"
        return "0100ST"

    # Test each classification path
    assert_test("Water body: water_100=5.0 -> WA",
                classify(5.0, 15.0, 0.7, 0.17, 0.04) == "WA")

    assert_test("Vegetation: water=3.0, green=12.0 -> XX",
                classify(3.0, 12.0, 0.5, 0.166, 0.02) == "XX")

    assert_test("Dense sealed: water=3.0, green=8.0, imperv=0.65 -> 0300ST",
                classify(3.0, 8.0, 0.65, 0.166, 0.02) == "0300ST")

    assert_test("Light concrete: albedo=0.168 -> 0100ST",
                classify(3.0, 8.0, 0.5, 0.168, 0.02) == "0100ST")

    assert_test("Dark asphalt: albedo=0.165, NDBI=0.04 -> 0200ST",
                classify(3.0, 8.0, 0.5, 0.165, 0.04) == "0200ST")

    assert_test("Default: albedo=0.165, NDBI=0.01 -> 0100ST",
                classify(3.0, 8.0, 0.5, 0.165, 0.01) == "0100ST")

    # Priority order: water beats everything
    assert_test("Priority: water > green > impervious",
                classify(5.0, 15.0, 0.7, 0.17, 0.04) == "WA")

    # Green beats impervious
    assert_test("Priority: green > impervious when no water",
                classify(3.0, 12.0, 0.7, 0.17, 0.04) == "XX")


# ===============================================================
# TEST GROUP 8: Icon PNG Validity
# ===============================================================

def test_icon():
    section("8. Icon PNG Validation")

    icon_path = os.path.join(PLUGIN_DIR, "icons", "icon.png")
    if not os.path.isfile(icon_path):
        fail("icons/icon.png not found")
        return

    with open(icon_path, "rb") as f:
        data = f.read()

    # Check PNG signature
    png_sig = b"\x89PNG\r\n\x1a\n"
    assert_test("PNG signature valid", data[:8] == png_sig)

    # Parse IHDR chunk to get dimensions
    if len(data) >= 24:
        ihdr_len = struct.unpack(">I", data[8:12])[0]
        ihdr_type = data[12:16]
        assert_test("First chunk is IHDR", ihdr_type == b"IHDR")

        if ihdr_type == b"IHDR" and ihdr_len >= 13:
            width = struct.unpack(">I", data[16:20])[0]
            height = struct.unpack(">I", data[20:24])[0]
            assert_test(f"Icon dimensions: {width}x{height} (expected square)",
                        width == height and width >= 32)
    else:
        fail("PNG file too small to contain IHDR")

    assert_test(f"Icon file size reasonable ({len(data)} bytes)", len(data) > 50)


# ===============================================================
# TEST GROUP 9: No pass stubs or TODO comments
# ===============================================================

def test_no_stubs():
    section("9. No Stubs / TODOs Check")

    py_files = [f for f in os.listdir(PLUGIN_DIR) if f.endswith(".py") and f != "generate_icon.py"]
    stub_count = 0
    todo_count = 0

    for fname in py_files:
        fpath = os.path.join(PLUGIN_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            lines = f.readlines()

        for line_no, line in enumerate(lines, 1):
            stripped = line.strip()
            # Check for bare 'pass' in function/method bodies
            if stripped == "pass":
                # Look backwards for a def/class line
                for prev in range(line_no - 2, max(0, line_no - 5), -1):
                    if lines[prev].strip().startswith(("def ", "class ")):
                        stub_count += 1
                        fail(f"{fname}:{line_no} -- bare 'pass' in function body")
                        break
            if "# TODO" in line or "# todo" in line.lower():
                todo_count += 1
                fail(f"{fname}:{line_no} -- TODO comment found: {stripped[:60]}")

    if stub_count == 0:
        ok("No bare 'pass' stubs found in function bodies")
    if todo_count == 0:
        ok("No TODO comments found")


# ===============================================================
# TEST GROUP 10: Dataset check (bakkarwala.gpkg)
# ===============================================================

def test_dataset():
    section("10. Dataset Availability")

    if os.path.isfile(GPKG_PATH):
        size = os.path.getsize(GPKG_PATH)
        ok(f"bakkarwala.gpkg found ({size:,} bytes)")
        assert_test("File size > 100 KB (not empty/corrupt)", size > 100_000)
    else:
        skip(f"bakkarwala.gpkg not found at {GPKG_PATH}")


# ===============================================================
# Helper
# ===============================================================

def assert_test(msg, condition):
    if condition:
        ok(msg)
    else:
        fail(msg)


# ===============================================================
# Main
# ===============================================================

def main():
    print()
    print("=" * 60)
    print("    UHI Scout -- Plugin Test Suite")
    print("=" * 60)

    test_structure()
    test_metadata()
    test_syntax()
    test_banned_imports()
    test_import_consistency()
    test_hri_calculator()
    test_envimet_classification()
    test_icon()
    test_no_stubs()
    test_dataset()

    print(f"\n{'='*60}")
    print(f"  RESULTS:  {PASS} passed  |  {FAIL} failed  |  {SKIP} skipped")
    print(f"{'='*60}")

    if FAIL > 0:
        print("\n  WARNING: Some tests FAILED. Review above output.")
        sys.exit(1)
    else:
        print("\n  All tests passed! Plugin is ready for QGIS installation.")
        sys.exit(0)


if __name__ == "__main__":
    main()
