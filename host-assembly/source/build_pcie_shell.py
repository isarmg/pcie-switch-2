"""Shared corner and STEP export helpers for the Storage Mini host."""

from pathlib import Path

import cadquery as cq
import numpy as np
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_AsIs, STEPControl_Writer

from print_models.build import planar_face, verify_wire, wire
from print_models.config import json_write, sha
from print_models.profiles import Segment, boundary

DEPTH, HEIGHT, WALL = 127.0, 50.8, 2.0
TOP = HEIGHT - WALL
TOL = 1e-5


def extend(segments, width):
    """Move each original corner as a rigid shape and reconnect only straight segments."""
    dx = (width - DEPTH) / 2
    corners = []
    for i in range(0, len(segments), 3):
        a, b, line = segments[i : i + 3]
        assert a.degree > 1 and b.degree > 1 and line.degree == 1
        shift = (dx if a.points[:, 0].mean() > 0 else -dx, 0)
        corners.append(tuple(Segment(s.degree, s.points + shift, s.knots) for s in (a, b)))
    return tuple(s for i, (a, b) in enumerate(corners)
                 for s in (a, b, Segment.line(b.points[-1], corners[(i + 1) % 4][0].points[0])))


def area_length(segments):
    area, length = np.sum([s.area_length() for s in segments], axis=0)
    return abs(area), length


def export(shape, filename):
    if not shape.isValid():
        raise ValueError(f"Invalid CAD shape: {filename.name}")
    writer = STEPControl_Writer()
    if writer.Transfer(shape.wrapped, STEPControl_AsIs) != IFSelect_RetDone:
        raise ValueError(f"STEP transfer failed: {filename.name}")
    if writer.Write(str(filename)) != IFSelect_RetDone:
        raise ValueError(f"STEP write failed: {filename.name}")
    readback = cq.importers.importStep(str(filename)).val()
    if not readback.isValid():
        raise ValueError(f"Invalid STEP readback: {filename.name}")
    return readback


def bounds(shape, lo, hi, width):
    b = shape.BoundingBox()
    got = [b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax]
    expected = [-width/2, -DEPTH/2, lo, width/2, DEPTH/2, hi]
    if max(abs(a-b) for a,b in zip(got, expected, strict=True)) > TOL:
        raise ValueError(f"Bounds mismatch: {got}")
    return got


def volume(shape, expected):
    properties = GProp_GProps()
    error = BRepGProp.VolumePropertiesGK_s(shape.wrapped, properties, 1e-9, True, True)
    got = properties.Mass()
    if error < 0 or abs(got/expected-1) > TOL:
        raise ValueError(f"Volume mismatch: {got}, expected {expected}")
    return got


