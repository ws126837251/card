"""Serve optimized GitHub Issue screenshots from the generated Pages site."""

import io
import re
import shutil
import sys
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageOps


IMAGE_TAG = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
SOURCE_ATTR = re.compile(r"\bsrc\s*=\s*(['\"])(.*?)\1", re.IGNORECASE | re.DOTALL)
ATTACHMENT = re.compile(
    r"https://github\.com/user-attachments/assets/([0-9a-fA-F-]{36})$"
)
MAX_SOURCE_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 25_000_000


def download_image(url):
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": "card-guide-image-optimizer/1.0"}
            )
            with urllib.request.urlopen(request, timeout=45) as response:
                data = response.read(MAX_SOURCE_BYTES + 1)
            if len(data) > MAX_SOURCE_BYTES:
                raise ValueError("source image exceeds 12 MiB")
            return data
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def optimize_image(data, target):
    with Image.open(io.BytesIO(data)) as original:
        if getattr(original, "n_frames", 1) != 1:
            raise ValueError("animated images need separate handling")
        if original.width * original.height > MAX_PIXELS:
            raise ValueError("image exceeds 25 million pixels")
        image = ImageOps.exif_transpose(original)
        has_alpha = "A" in image.getbands() or "transparency" in image.info
        image = image.convert("RGBA" if has_alpha else "RGB")
        image.save(target, "WEBP", quality=85, method=6)


def add_load_hints(tag, first_image):
    closing = "/>" if tag.endswith("/>") else ">"
    attributes = ""
    if not first_image and not re.search(r"\bloading\s*=", tag, re.IGNORECASE):
        attributes += ' loading="lazy"'
    if not re.search(r"\bdecoding\s*=", tag, re.IGNORECASE):
        attributes += ' decoding="async"'
    return tag[: -len(closing)] + attributes + closing


def main(docs_dir, cache_dir):
    post_dir = docs_dir / "post"
    pages = sorted(post_dir.glob("*.html"))
    if not pages:
        raise FileNotFoundError("generated post pages are missing")

    output_dir = docs_dir / "post-images"
    output_dir.mkdir(exist_ok=True)
    optimized = set()
    source_bytes = 0
    output_bytes = 0
    references = 0

    def get_image(asset_id, url):
        nonlocal source_bytes, output_bytes
        target = output_dir / (asset_id + ".webp")
        if asset_id in optimized:
            return target
        cached = cache_dir / target.name
        if cached.is_file():
            shutil.copyfile(cached, target)
        else:
            data = download_image(url)
            temporary = target.with_suffix(".webp.tmp")
            try:
                optimize_image(data, temporary)
                if temporary.stat().st_size >= len(data):
                    temporary.unlink()
                    return None
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
            source_bytes += len(data)
            output_bytes += target.stat().st_size
        with Image.open(target) as image:
            image.verify()
        optimized.add(asset_id)
        return target

    for page in pages:
        html = page.read_text(encoding="utf-8")
        image_index = 0

        def replace_tag(match):
            nonlocal image_index, references
            tag = match.group(0)
            source = SOURCE_ATTR.search(tag)
            if source is None:
                return tag
            attachment = ATTACHMENT.fullmatch(source.group(2))
            if attachment is None:
                return tag
            asset_id = attachment.group(1).lower()
            target = get_image(asset_id, source.group(2))
            if target is None:
                return tag
            new_source = "../post-images/" + target.name
            tag = tag[: source.start(2)] + new_source + tag[source.end(2) :]
            tag = add_load_hints(tag, first_image=image_index == 0)
            image_index += 1
            references += 1
            return tag

        updated = IMAGE_TAG.sub(replace_tag, html)
        if updated != html:
            page.write_text(updated, encoding="utf-8")

    for stale in output_dir.glob("*.webp"):
        if stale.stem not in optimized:
            stale.unlink()

    print(
        "Optimized {} image references ({} unique); downloaded {} bytes, "
        "wrote {} new bytes".format(
            references, len(optimized), source_bytes, output_bytes
        )
    )


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: optimize-post-images.py DOCS_DIR CACHE_DIR")
    main(Path(sys.argv[1]), Path(sys.argv[2]))
