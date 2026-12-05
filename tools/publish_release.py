r"""Prepare a firmware release for the MD4 gauge.

Usage (from the repo folder):
    python tools/publish_release.py PATH\TO\HBM_4in_TCU.ino.bin 1.1 "New gear page, faster boost number"
    [--key C:\Users\User\Documents\Arduino\MD4-keys\md4_ota_private.pem]

What it does:
  1. copies the .bin to firmware/MD4_V<version>.bin
  2. signs the SHA-256 of the file with the private key (ECDSA P-256, DER, base64)
  3. rewrites version.json (the file the gauge checks)
Then commit and push; the gauges see the new version from that moment. The private key must never be added to this repo.
Needs:  pip install cryptography
"""
import argparse
import base64
import hashlib
import json
import os
import shutil
import sys

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils

DEFAULT_KEY = r"C:\Users\User\Documents\Arduino\MD4-keys\md4_ota_private.pem"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bin")
    ap.add_argument("version", help="e.g. 1.1")
    ap.add_argument("notes", help="one line shown on the gauge (max 60 characters)")
    ap.add_argument("--key", default=DEFAULT_KEY)
    a = ap.parse_args()

    parts = a.version.split(".")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        sys.exit("version must look like 1.1")
    if len(a.notes) > 60:
        sys.exit("notes: 60 characters at most (the gauge screen is small)")

    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data = open(a.bin, "rb").read()
    if len(data) < 100000 or data[0] != 0xE9:
        sys.exit("this does not look like an ESP32 app image (use HBM_4in_TCU.ino.bin, not the merged / bootloader file)")
    if (b"MD4 V" + a.version.encode()) not in data:
        sys.exit(f"this .bin does not say 'MD4 V{a.version}': it is an old build. Set FW_VER_MINOR / FW_VERSION in fw_version.h to {a.version}, "
                 "then Sketch > Export Compiled Binary again, and use the new file.")
    name = f"MD4_V{a.version}.bin"
    shutil.copyfile(a.bin, os.path.join(repo, "firmware", name))

    digest = hashlib.sha256(data).digest()
    key = serialization.load_pem_private_key(open(a.key, "rb").read(), password=None)
    sig = key.sign(digest, ec.ECDSA(utils.Prehashed(hashes.SHA256())))

    info = {
        "product": "MD4",
        "version": a.version,
        "file": "firmware/" + name,
        "size": len(data),
        "sha256": digest.hex(),
        "sig": base64.b64encode(sig).decode(),
        "notes": a.notes,
    }
    with open(os.path.join(repo, "version.json"), "w", newline="\n") as f:
        json.dump(info, f, indent=2)
        f.write("\n")
    print("wrote firmware/" + name + " and version.json")
    print("next:  git add -A  &&  git commit -m \"Release V" + a.version + "\"  &&  git push")


if __name__ == "__main__":
    main()
