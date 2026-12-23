"""Compare actual JS package generator output with the Python generator."""
import json
import sys
from satellite.build import build

count=0
for line in sys.stdin:
    devices, output = json.loads(line)
    pairs=[row[:2] for row in devices]
    calendars={row[1]:row[2] for row in devices if len(row)>2}
    players={row[1]:row[3] for row in devices if len(row)>3}
    assert output == build(pairs,"conversation.claude",calendars,players)
    count+=1
assert count==8
print("Matched all seven generation combinations and one linked three-room configuration.")
