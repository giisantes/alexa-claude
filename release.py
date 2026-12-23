"""Package only the explicitly named project files. Exclude local configurations."""
from zipfile import ZipFile, ZIP_DEFLATED
from pathlib import Path

sources = """README.md Setup.md Start.html release.py stock/__init__.py stock/en-GB.json
stock/handler.py stock/lambda.zip satellite/__init__.py satellite/check.jinja
satellite/build.py satellite/page.py satellite/setup.template.html satellite/voice.txt
tests/__init__.py tests/test_project.py tests/page.js tests/compare.py""".split()
with ZipFile("stock/lambda.zip","w",ZIP_DEFLATED) as z:
    z.write("stock/handler.py","handler.py")
with ZipFile("stock/lambda.zip") as z:
    assert z.testzip() is None and z.namelist()==["handler.py"]
with ZipFile("Jarvis-Echo.zip","w",ZIP_DEFLATED) as z:
    for file in sources:
        z.write(file,"jarvis-v2/"+file)
with ZipFile("Jarvis-Echo.zip") as z:
    assert z.testzip() is None and len(z.namelist()) == len(sources)
    print("Verified",len(sources),"files including standalone Lambda package")
