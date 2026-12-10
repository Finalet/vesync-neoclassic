"""Build translations/en.json from strings.json.

Home Assistant core resolves "[%key:...%]" references at build time, but a
custom integration ships the resolved file, so this does the same.

Usage:
    python scripts/build_translations.py <path to homeassistant package>
"""

import json
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
INTEGRATION = REPO_ROOT / "custom_components" / "vesync"
KEY_RE = re.compile(r"\[%key:([a-z0-9_:]+)%\]")


def main() -> None:
    """Write translations/en.json."""
    ha_package = Path(sys.argv[1])
    strings = json.loads((INTEGRATION / "strings.json").read_text(encoding="utf-8"))
    sources = {
        "common": json.loads((ha_package / "strings.json").read_text(encoding="utf-8"))[
            "common"
        ],
        "component": {"vesync": strings},
    }

    def lookup(path: str) -> str:
        node: object = sources
        for part in path.split("::"):
            node = node[part]  # type: ignore[index]
        if not isinstance(node, str):
            raise TypeError(path)
        return resolve(node)

    def resolve(value: object) -> object:
        if isinstance(value, dict):
            return {key: resolve(item) for key, item in value.items()}
        if isinstance(value, str):
            return KEY_RE.sub(lambda match: lookup(match.group(1)), value)
        return value

    resolved = resolve(strings)
    if "[%key:" in json.dumps(resolved):
        sys.exit("Unresolved references left")
    target = INTEGRATION / "translations" / "en.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(
        json.dumps(resolved, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote {target}")


if __name__ == "__main__":
    main()
