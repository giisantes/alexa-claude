from pathlib import Path
import json
if __package__:
    from .build import build, MODELS
else:
    from build import build, MODELS

root = Path(__file__).parent
# Share the exact same router and actions between CLI and browser.
templates = {m: build([(m,"assist_satellite.roomplaceholder")], "conversation.agentplaceholder")
             for m in MODELS}
page = (root / "setup.template.html").read_text()
(root.parent / "Start.html").write_text(page.replace("/*PACKAGES*/", json.dumps(templates)))
