"""Verify the exported native KiCad XML, excluding power flags and NC stubs."""
import sys
from xml.etree import ElementTree as ET

expected = {
    "/EPR_BUCK_IN": "C3:1 Q1:5 Q1:6 Q1:7 Q1:8 U2:8",
    "/EPR_BUS_OUT": "C1:1 C2:2 Q1:1 Q1:2 Q1:3 U2:1 U2:5",
    "/GD": "Q1:4 U2:6",
    "/GND": "C1:2 C3:2 U2:2",
    "/VCAP": "C2:1 U2:4",
}
actual = {}
nc = set()
for net in ET.parse(sys.argv[1]).findall("./nets/net"):
    name = net.attrib["name"]
    pins = {f"{n.attrib['ref']}:{n.attrib['pin']}" for n in net.findall("node")
            if not n.attrib["ref"].startswith("#")}
    if name.startswith("unconnected-"):
        nc |= pins
    else:
        actual[name] = pins
if actual != {k:set(v.split()) for k,v in expected.items()} or nc != {"U2:3","U2:7"}:
    raise SystemExit(f"netlist mismatch: {actual}, NC {nc}")
print("5 nets, 20 connected physical pins, 2 explicit NC")
