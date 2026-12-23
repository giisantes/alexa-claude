"""Check an extracted release or source tree without accessing credentials or devices."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from release import SOURCES


def main():
    if not __debug__:
        raise SystemExit("Run without -O so that integrity checks are enabled.")
    try:
        import jinja2
    except ImportError:
        raise SystemExit("Full validation requires Jinja2 in your test interpreter.")
    python = [sys.executable, "-B", "-m"]
    subprocess.run([*python, "unittest", "-v"],check=True)
    browser = subprocess.run(["node","tests/page.js"],stdout=subprocess.PIPE,check=True)
    subprocess.run([*python,"tests.compare"],input=browser.stdout,check=True)
    from stock.stack import bundled
    handler = bundled().encode()
    with ZipFile("stock/lambda.zip") as z:
        assert z.namelist()==["handler.py"] and z.read("handler.py")==handler
    stack = json.loads(Path("stock/stack.json").read_text())
    assert stack["Resources"]["Jarvis"]["Properties"]["InlineCode"].encode()==handler
    if Path("Jarvis-Echo.zip").is_file():
        with ZipFile("Jarvis-Echo.zip") as z:
            assert z.namelist()==["jarvis-v2/"+s for s in SOURCES]
            for s in SOURCES:
                assert z.read("jarvis-v2/"+s)==Path(s).read_bytes(), s
    print("Release checks passed. Cloud, voice recognition and hardware are untested.")


if __name__ == "__main__":
    main()
