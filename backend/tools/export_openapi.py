"""Tulis spesifikasi OpenAPI ke ../docs/openapi.json (urutan kunci tetap, agar diff rapi).

Pemakaian: python -m tools.export_openapi [--out ../docs/openapi.json] [--check]
`--check` tidak menulis; keluar dengan kode 1 bila berkas berbeda dari aplikasi saat ini.
"""
import argparse
import json
import sys
from pathlib import Path

from app.main import app


def render() -> str:
    return json.dumps(app.openapi(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="../docs/openapi.json")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text, path = render(), Path(args.out)
    if args.check:
        if not path.exists() or path.read_text() != text:
            sys.exit("%s tidak sinkron dengan aplikasi. Jalankan: python -m tools.export_openapi" % path)
        print("%s sinkron." % path)
        return
    path.write_text(text)
    print("Ditulis: %s" % path)


if __name__ == "__main__":
    main()
