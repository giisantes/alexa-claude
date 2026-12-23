import json,sys
from satellite.build import build

count=0
for line in sys.stdin:
    devices, output = json.loads(line)
    assert output == build(devices, "conversation.claude")
    count+=1
assert count==7
print("All seven browser and CLI configurations matched.")
