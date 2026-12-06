"""Let Gmeek pin articles through hidden Issue metadata without GitHub's pin cap."""

import sys
from pathlib import Path


ANCHOR = '            if "timestamp" in postConfig:\n'
PIN_OVERRIDE = '''            for pin_marker in re.findall(
                r'(?m)^<!--[ \\t]*##([^\\r\\n]*?)##[ \\t]*-->[ \\t]*$', issue.body or ''
            ):
                try:
                    pin_config = json.loads(pin_marker)
                except json.JSONDecodeError:
                    continue
                if type(pin_config.get("top")) is int and pin_config["top"] in (0, 1):
                    self.blogBase[listJsonName][postNum]["top"] = pin_config["top"]
'''


def patch_source(source):
    if PIN_OVERRIDE in source:
        return source
    if source.count(ANCHOR) != 1:
        raise ValueError("Gmeek pin insertion point changed")
    return source.replace(ANCHOR, PIN_OVERRIDE + ANCHOR)


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: enable-unlimited-pins.py GMEEK_PY")
    source_path = Path(sys.argv[1])
    source = source_path.read_text(encoding="utf-8")
    patched = patch_source(source)
    source_path.write_text(patched, encoding="utf-8")
    print("Enabled unlimited article pins through Issue metadata")


if __name__ == "__main__":
    main()
