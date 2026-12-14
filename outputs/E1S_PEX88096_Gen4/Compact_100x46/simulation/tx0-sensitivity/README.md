# PCIe Gen4 upstream CPU TX0 sensitivity, not a compliance simulation
KiCad's pcbnew API measured existing route geometry and the library footprint values, not electromagnetic or material properties. Baseline Compact_100x46 TX0 across its coupling capacitors: 71.0113 mm P, 71.7561 mm N on copper, eight vias per leg, and 220 nF cap in each leg. Lengths omit the vertical via travel. The 0.7447 mm planar mismatch maps to 4.44–5.21 ps for effective permittivity 3.2–4.4, before package/layer/via variation.

`channel.py` runs a linear AC phasor circuit model at 1/4/8/12/16 GHz: two uncoupled 42.5 Ω odd-mode lines, effective permittivity 3.2/3.8/4.4, 8 GHz copper/dielectric loss assumption 0.15/0.30/0.60 dB per cm with f^0.7 scaling; lumped via L=0.20/0.40/0.65 nH and C=0.10/0.18/0.30 pF per via; nominal 220 nF capacitor with illustrative ESL 0.10/0.20/0.35 nH and ESR 0.03 Ω. All quantities except planar lengths, via counts and marked capacitance are assumptions. Cases are sensitivity samples, not guaranteed extrema; lumped vias cannot model stub resonances.

At 8 GHz (Nyquist for Gen4 at 16 GT/s), calculated PCB-only differential insertion loss is 1.14 / 2.41 / 4.48 dB. These are not measured losses and cannot certify a channel. No verified stackup, via antipads/stubs, connector/package models, crosstalk, resulting equalized eye, or BER. Prioritize confirming pair geometry, layer stackup and launch/via models before allocating a board channel margin. Input geometry extracted with `/usr/bin/python3 extract.py /path/to/E1S_12_100x46_Routed.kicad_pcb > route.json`; re-run calculations with `python channel.py`.
PCIe 4.0 speed reference: https://pcisig.com/faq?field_category_value%5B%5D=pci_express_4.0

## Reproduction
PCB snapshot reproduced against `outputs/E1S_PEX88096_Gen4/Compact_100x46/E1S_12_100x46_Routed.kicad_pcb`, SHA-256 `747ac2e76d7d7d526a38ed386f1abd5b98c3b9c2cf4f155dd56dde1897bd69a1`. This identifies the pre-continuation baseline, not arbitrary subsequent routing. PCB extraction uses KiCad pcbnew 10.0.8 with its matching Python bindings. NumPy 2.3.5 was used with Python 3.12 for the AC sweep.

From this folder, with PCB set to the absolute source path:
```sh
sha256sum "$PCB"
env XDG_CONFIG_HOME=/tmp/pcie-kicad-config /usr/bin/python3 extract.py "$PCB" > route.recheck.json
cmp route.json route.recheck.json
python channel.py
```

The published PCB at commit `ad5c470a078783c536561148d37a2e75d029b6c3`
has the same extracted TX0 input byte for byte, despite unrelated working-tree
changes. Its PCB SHA-256 is
`8eaffa20812704805a3154250f188cb7cc5dcc1a196cb7f934c1289fb38e5ab6`.
