"""Produce an editable review schematic for the recovered boot circuitry."""

import argparse
import json
from pathlib import Path
from runpy import run_path


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "UX5406SA_Host" / "generate_ux5406sa_host.py"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("schematic", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    scope = run_path(str(BASE))
    Component, Sheet, grouped, split = (scope[k] for k in ("Component", "Sheet", "grouped", "split_rows"))
    schema = Sheet.write.__globals__
    schema["ROOT"], schema["PROJECT"] = args.schematic.parent.resolve(), args.schematic.stem
    diagram = Sheet(args.schematic.stem, "258V | recovered SPI boot circuit")
    diagram.note("258V · 启动 SPI 复用与板载闪存", (18.0, 16.0), 2.1)
    diagram.note("接口边界为 EC、待机电源及上电时序。跳线装配状态和两颗 MOS 器件料号待核。",
                 (18.0, 22.0), 1.1)

    choices = manifest["placed"]
    chip_places = [(62, 63), (165, 63), (266, 63), (362, 63)]
    options = [(key, val) for key, val in choices.items() if key[:1] in ("U", "Q")]
    for (source, found), (x, y) in zip(options, chip_places):
        pins = grouped(found["pin_nets"])
        comp = Component("Boot_" + source, found["ref"], found["part"], source)
        comp.add_unit(split(sorted(pins), pins), width=20.32)
        diagram.mount(comp, 1, x, y)

    rest = [(source, found) for source, found in choices.items() if source[:1] not in ("U", "Q")]
    for index, (source, found) in enumerate(rest):
        column, row = divmod(index, 7)
        x, y = 62 + column * 100, 112 + row * 17.5
        left, right = sorted(found["pin_nets"].items())
        comp = Component("Boot_" + source, found["ref"], found["part"], source)
        comp.add_unit(([(left[1], left[1], [left[0]])], [(right[1], right[1], [right[0]])]),
                      width=5.08, half_height=1.27, show_names=False)
        diagram.mount(comp, 1, x, y)

    cpu = {ball: signal for signal, endpoints in manifest["required_groups"].items()
           for ref, ball in endpoints if ref == "U9001"}
    groups = grouped(cpu)
    cpu_boundary = Component("Boot_U9001_SPI0", "U9001", "258V SPI0 球位", "Native host CPU pins")
    cpu_boundary.add_unit(split(sorted(groups), groups), width=27.94)
    diagram.mount(cpu_boundary, 1, 72, 249)
    diagram.note("真实整机启动还依赖适配的 BIOS、EC、PMIC 配置与电源良好时序。", (161, 250), 1.0)
    for index, item in enumerate(diagram.items):
        if any(f'(reference "{field["ref"]}")' in item for field in choices.values() if field["dnp"]):
            diagram.items[index] = item.replace("(dnp no)", "(dnp yes)")
    diagram.write()
    print(f"Created {args.schematic} from {len(choices)} device and {len(cpu)} CPU terminal mappings")


if __name__ == "__main__":
    main()
