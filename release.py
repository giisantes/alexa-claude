"""Build deterministic, allowlisted distributions. No credentials or local configs."""
from pathlib import Path
import runpy
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from stock.stack import generate, bundled

SOURCES = """README.md Wake.md Setup.md Cloud.md Start.html release.py verify.py
stock/__init__.py stock/en-GB.json stock/handler.py stock/desk.py stock/lambda.zip
stock/stack.py stock/stack.json stock/preview.py
satellite/__init__.py satellite/check.jinja satellite/build.py satellite/page.py
satellite/setup.template.html satellite/voice.txt tests/__init__.py tests/test_project.py
tests/page.js tests/compare.py tests/test_voice.py tests/test_render.py tests/test_desk.py tests/test_claude_responses.py
satellite/bridge.py satellite/continuous.py satellite/check_wake.py tests/test_continuous.py satellite/commands.py satellite/commands.yaml""".split()


def archive(target, entries):
    with ZipFile(target,"w") as z:
        for name, source in entries.items():
            data = source if isinstance(source,bytes) else Path(source).read_bytes()
            info = ZipInfo(name)
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(target) as z:
        assert z.testzip() is None and z.namelist()==list(entries)
        for name, source in entries.items():
            assert z.read(name) == (source if isinstance(source,bytes) else Path(source).read_bytes())


if __name__ == "__main__":
    from satellite.commands import package
    import json
    Path("satellite/commands.yaml").write_text(json.dumps(package(),indent=2)+"\n")
    generate()
    runpy.run_module("satellite.page",run_name="__main__")
    archive("stock/lambda.zip",{"handler.py":bundled().encode()})
    archive("Jarvis-Echo.zip",{"jarvis-v2/"+s:s for s in SOURCES})
    print(f"Verified {len(SOURCES)} release files, including standalone Lambda package.")
