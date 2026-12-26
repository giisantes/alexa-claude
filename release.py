"""Regenerate the files built from source: the setup page, command package and skill upload."""
import json
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from satellite.commands import package
from stock.stack import generate, bundled

if __name__ == "__main__":
    Path("satellite/commands.yaml").write_text(json.dumps(package(),indent=2)+"\n")
    runpy.run_module("satellite.page",run_name="__main__")
    generate()
    info = ZipInfo("handler.py")
    info.external_attr = 0o100644 << 16
    with ZipFile("stock/lambda.zip","w") as z:
        z.writestr(info,bundled(),compress_type=ZIP_DEFLATED)
    print("Regenerated Start.html, satellite/commands.yaml, stock/stack.json and stock/lambda.zip.")
