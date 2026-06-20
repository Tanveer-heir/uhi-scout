"""
install.py
----------
Run from terminal to install the UHI Scout plugin
into the QGIS plugins directory.

Usage:
    python install.py
"""

import os
import sys
import shutil
import platform


def get_qgis_plugins_path() -> str:
    """Determine the QGIS plugins directory for the current OS."""
    system = platform.system()

    if system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        if not appdata:
            appdata = os.path.expanduser("~\\AppData\\Roaming")
        return os.path.join(
            appdata, "QGIS", "QGIS3", "profiles", "default", "python", "plugins"
        )
    elif system == "Darwin":  # macOS
        return os.path.expanduser(
            "~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins"
        )
    else:  # Linux and others
        return os.path.expanduser(
            "~/.local/share/QGIS/QGIS3/profiles/default/python/plugins"
        )


def main():
    # Source directory: the uhi_scout folder next to this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    src_dir = os.path.join(script_dir, "uhi_scout")

    if not os.path.isdir(src_dir):
        print(f"ERROR: Source folder not found: {src_dir}")
        print("Make sure 'uhi_scout/' exists next to install.py")
        sys.exit(1)

    # Verify critical files exist
    critical_files = [
        "__init__.py",
        "metadata.txt",
        "uhi_scout.py",
        "hri_calculator.py",
        "symbology.py",
        "layer_loader.py",
        "hri_dock.py",
        "envimet_exporter.py",
        "report_generator.py",
    ]

    missing = []
    for fname in critical_files:
        if not os.path.isfile(os.path.join(src_dir, fname)):
            missing.append(fname)

    if missing:
        print("ERROR: Missing critical files in uhi_scout/:")
        for f in missing:
            print(f"  - {f}")
        sys.exit(1)

    # Destination
    plugins_dir = get_qgis_plugins_path()
    dest_dir = os.path.join(plugins_dir, "uhi_scout")

    # Create plugins directory if needed
    os.makedirs(plugins_dir, exist_ok=True)

    # Remove old install if present
    if os.path.exists(dest_dir):
        print(f"Removing previous installation at: {dest_dir}")
        shutil.rmtree(dest_dir)

    # Copy the plugin folder
    shutil.copytree(src_dir, dest_dir)

    # Verify the copy
    installed_init = os.path.join(dest_dir, "__init__.py")
    if not os.path.isfile(installed_init):
        print("ERROR: Installation copy failed — __init__.py not found at destination")
        sys.exit(1)

    print("=" * 60)
    print("  UHI Scout -- installed successfully!")
    print("=" * 60)
    print()
    print(f"  Plugin path: {dest_dir}")
    print()
    print("  Files installed:")
    for root, dirs, files in os.walk(dest_dir):
        level = root.replace(dest_dir, "").count(os.sep)
        indent = "    " + "  " * level
        print(f"{indent}{os.path.basename(root)}/")
        sub_indent = "    " + "  " * (level + 1)
        for f in sorted(files):
            fpath = os.path.join(root, f)
            size = os.path.getsize(fpath)
            print(f"{sub_indent}{f}  ({size:,} bytes)")
    print()
    print("  Next steps:")
    print("  1. Open QGIS")
    print("  2. Plugins > Manage and Install Plugins > Installed")
    print("  3. Tick 'UHI Scout' to enable")
    print("  4. Click the toolbar icon or use Plugins menu to open the dock")
    print()


if __name__ == "__main__":
    main()
