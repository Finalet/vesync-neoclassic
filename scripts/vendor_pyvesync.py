"""Copy a pyvesync checkout into the integration under its own import path.

The integration ships its own copy of pyvesync (3.6.0 plus the NeoClassic
changes) so it never clashes with the pyvesync release that Home Assistant's
built-in VeSync integration installs.

Usage:
    python scripts/vendor_pyvesync.py <path to pyvesync checkout>
"""

from pathlib import Path
import re
import shutil
import sys

PACKAGE = "custom_components.vesync.pyvesync"
REPO_ROOT = Path(__file__).resolve().parent.parent
TARGET = REPO_ROOT / "custom_components" / "vesync" / "pyvesync"

IMPORT_RE = re.compile(r"^(\s*)(from|import) pyvesync\b", re.MULTILINE)
# Logger lookups by the package's root name, so debug logging still works.
LOGGER_NAMES = (
    ("logging.getLogger('pyvesync')", f"logging.getLogger('{PACKAGE}')"),
    ("pkg_root = 'pyvesync'", f"pkg_root = '{PACKAGE}'"),
)


def main() -> None:
    """Vendor pyvesync."""
    checkout = Path(sys.argv[1]).resolve()
    source = checkout / "src" / "pyvesync"
    if not (source / "vesync.py").is_file():
        sys.exit(f"{source} is not a pyvesync package")

    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(
        source, TARGET, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    shutil.copy(checkout / "LICENSE", TARGET / "LICENSE")

    for path in TARGET.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        new = IMPORT_RE.sub(rf"\1\2 {PACKAGE}", text)
        for old, replacement in LOGGER_NAMES:
            new = new.replace(old, replacement)
        if new != text:
            path.write_text(new, encoding="utf-8", newline="\n")

    leftovers = [
        f"{path.relative_to(TARGET)}:{number}"
        for path in TARGET.rglob("*.py")
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if re.match(r"\s*(from|import) pyvesync\b", line)
    ]
    if leftovers:
        sys.exit(f"Unrewritten imports: {leftovers}")
    print(f"Vendored {source} into {TARGET}")


if __name__ == "__main__":
    main()
