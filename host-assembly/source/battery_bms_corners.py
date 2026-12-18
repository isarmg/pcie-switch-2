"""Four protection board and component check gauges, with no retention CAD."""
import cadquery as cq
from copper_core import block
from pd6_dock_mount import CORNER_RECTS,z_stack
def board_gauges():
    z0=z_stack()["battery"][0]
    boards=[]; components=[]
    for rect in CORNER_RECTS:
        sx=1 if rect[0]>0 else -1
        sy=1 if rect[1]>0 else -1
        def part(x0,y0,x1,y1,za,zb):
            return block((min(sx*x0,sx*x1),min(sy*y0,sy*y1),
                          max(sx*x0,sx*x1),max(sy*y0,sy*y1)),z0+za,z0+zb)
        boards.append(part(38,38,51,48,1.8,3.4))
        components.append(cq.Compound.makeCompound([
            part(39.3,39.3,49.7,46.7,.25,1.8),
            part(39.3,39.3,49.7,46.7,3.4,7.8)]))
    return boards,components
