"""Run every offline check. Uses no credentials, network or devices."""
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from stock.stack import bundled, template


def main():
    if not __debug__:
        raise SystemExit("Run without -O so that integrity checks are enabled.")
    try:
        import jinja2  # noqa: F401
    except ImportError:
        raise SystemExit("Full validation requires Jinja2 in your test interpreter.")
    python = [sys.executable, "-B", "-m"]
    subprocess.run([*python, "unittest", "-v"],check=True)
    browser = subprocess.run(["node","tests/page.js"],stdout=subprocess.PIPE,check=True)
    subprocess.run([*python,"tests.compare"],input=browser.stdout,check=True)
    with ZipFile("stock/lambda.zip") as z:
        assert z.namelist()==["handler.py"] and z.read("handler.py")==bundled().encode(), "Run release.py"
    assert json.loads(Path("stock/stack.json").read_text())==template(), "Run release.py"
    print("Checks passed. Alexa, voice recognition, Home Assistant and hardware are untested.")


if __name__ == "__main__":
    main()
