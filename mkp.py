#!/usr/bin/env python3
"""Builds dist/whatsapp_arabybot-<version>.mkp, the package Checkmk installs.

An MKP is a gzipped tar: the manifest as "info" (Python) and "info.json", and one tar for each kind of file.
"""
import io
import json
import pathlib
import pprint
import tarfile

here = pathlib.Path(__file__).resolve().parent
VERSION = "1.0.0"
MTIME = 1798020000  # the same files always make the same package

manifest = {
    "title": "WhatsApp notifications (ArabyBot)",
    "name": "whatsapp_arabybot",
    "version": VERSION,
    "version.packaged": "2.4.0",
    "version.min_required": "2.3.0",
    "version.usable_until": None,
    "author": "ArabyBot",
    "download_url": "https://arabybot.com/integrations/checkmk?lang=en",
    "description": (here / "description.md").read_text(encoding="utf-8"),
    "files": {"notifications": ["whatsapp_arabybot"]},
}


def tar(files, mode, compress=""):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w" + compress, format=tarfile.GNU_FORMAT) as archive:
        for name, content in files:
            entry = tarfile.TarInfo(name)
            entry.size, entry.mode, entry.mtime = len(content), mode, MTIME
            archive.addfile(entry, io.BytesIO(content))
    return data.getvalue()


script = tar([("whatsapp_arabybot", (here / "whatsapp_arabybot").read_bytes())], 0o700)
package = here / "dist" / ("whatsapp_arabybot-%s.mkp" % VERSION)
package.parent.mkdir(exist_ok=True)
package.write_bytes(tar([
    ("info", (pprint.pformat(manifest) + "\n").encode()),
    ("info.json", json.dumps(manifest).encode()),
    ("notifications.tar", script),
], 0o644, ":gz"))
print(package.relative_to(here))
