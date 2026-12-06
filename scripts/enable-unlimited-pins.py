"""Let Gmeek pin articles through hidden Issue metadata without GitHub's pin cap."""

import sys
from pathlib import Path


ANCHOR = '            if "timestamp" in postConfig:\n'
SORT_ANCHOR = '        self.blogBase["postListJson"]=dict(sorted(self.blogBase["postListJson"].items(),key=lambda x:(x[1]["top"],x[1]["createdAt"]),reverse=True))#使列表由时间排序\n'
EXPORT_ANCHOR = '    del blog.blogBase["postListJson"][i]["top"]\n'
PIN_OVERRIDE = '''            self.blogBase[listJsonName][postNum]["nativePinned"] = self.blogBase[listJsonName][postNum]["top"]
            for pin_marker in re.findall(
                r'(?m)^<!--[ \\t]*##([^\\r\\n]*?)##[ \\t]*-->[ \\t]*$', issue.body or ''
            ):
                try:
                    pin_config = json.loads(pin_marker)
                except json.JSONDecodeError:
                    continue
                if not isinstance(pin_config, dict):
                    continue
                if type(pin_config.get("top")) is int and pin_config["top"] in (0, 1):
                    self.blogBase[listJsonName][postNum]["top"] = max(
                        self.blogBase[listJsonName][postNum]["nativePinned"], pin_config["top"]
                    )
                if type(pin_config.get("order")) is int and pin_config["order"] > 0:
                    self.blogBase[listJsonName][postNum]["pinOrder"] = pin_config["order"]
'''
PIN_SORT = '''        def pin_sort_key(item):
            post = item[1]
            order = post.get("pinOrder") if post["top"] else None
            return (post.get("nativePinned", 0), post["top"], order is not None,
                    -order if order is not None else 0, post["createdAt"])
        self.blogBase["postListJson"] = dict(sorted(self.blogBase["postListJson"].items(), key=pin_sort_key, reverse=True))
'''
EXPORT_STRIP = ('    blog.blogBase["postListJson"][i].pop("pinOrder", None)\n'
                '    blog.blogBase["postListJson"][i].pop("nativePinned", None)\n')


def patch_source(source):
    if PIN_OVERRIDE in source and PIN_SORT in source and EXPORT_STRIP in source:
        return source
    if source.count(ANCHOR) != 1 or source.count(SORT_ANCHOR) != 1 or source.count(EXPORT_ANCHOR) != 1:
        raise ValueError("Gmeek pin insertion points changed")
    return (source.replace(ANCHOR, PIN_OVERRIDE + ANCHOR)
            .replace(SORT_ANCHOR, PIN_SORT)
            .replace(EXPORT_ANCHOR, EXPORT_ANCHOR + EXPORT_STRIP))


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
