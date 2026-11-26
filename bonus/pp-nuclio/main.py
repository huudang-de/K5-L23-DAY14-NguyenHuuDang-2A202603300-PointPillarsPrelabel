import base64
import json
import math
import struct

import numpy as np
from vf_pp.core import VF_NAMES, Config, Detector


def _inv_intensity(rgb_u32: np.ndarray) -> np.ndarray:
    """Invert vf_common.intensity_gray log compression from packed RGB."""
    g = (rgb_u32 & 0xFF).astype(np.float32)
    t = np.clip((g - 40.0) / 215.0, 0.0, 1.0)
    inten = np.expm1(t * math.log1p(50.0))
    inten[g <= 40.0] = 0.0
    return inten


def parse_pcd(raw_bytes: bytes) -> np.ndarray:
    """Parse binary or ASCII PCD (x y z rgb) into (N, 4) float32 [x, y, z, intensity]."""
    pos = 0
    fields = []
    sizes = []
    types = []
    points = 0
    data_mode = "binary"

    while True:
        nl = raw_bytes.find(b"\n", pos)
        if nl == -1:
            raise ValueError("Invalid PCD header")
        line = raw_bytes[pos:nl].decode("ascii", errors="ignore").strip()
        pos = nl + 1
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        key = parts[0].upper()
        if key == "FIELDS":
            fields = parts[1:]
        elif key == "SIZE":
            sizes = [int(x) for x in parts[1:]]
        elif key == "TYPE":
            types = parts[1:]
        elif key == "POINTS":
            points = int(parts[1])
        elif key == "DATA":
            data_mode = parts[1].lower()
            break

    if data_mode == "ascii":
        text = raw_bytes[pos:].decode("ascii", errors="ignore").strip().splitlines()
        arr = np.loadtxt(text, dtype=np.float32)
        if arr.ndim == 1:
            arr = arr[None, :]
        ix, iy, iz = fields.index("x"), fields.index("y"), fields.index("z")
        if "rgb" in fields:
            irgb = fields.index("rgb")
            rgb_u32 = arr[:, irgb].astype(np.uint32)
            inten = _inv_intensity(rgb_u32)
        elif "intensity" in fields:
            inten = arr[:, fields.index("intensity")].astype(np.float32)
        else:
            inten = np.zeros(len(arr), dtype=np.float32)
        return np.column_stack([arr[:, ix], arr[:, iy], arr[:, iz], inten]).astype(np.float32)

    if data_mode != "binary":
        raise ValueError(f"Unsupported PCD DATA mode: {data_mode}")

    type_map = {("F", 4): "f4", ("F", 8): "f8", ("U", 4): "u4", ("I", 4): "i4", ("U", 1): "u1", ("U", 2): "u2"}
    dtype_fields = [(name, "<" + type_map[(t, s)]) for name, t, s in zip(fields, types, sizes)]
    dt = np.dtype(dtype_fields)
    payload = raw_bytes[pos : pos + points * dt.itemsize]
    rec = np.frombuffer(payload, dtype=dt, count=points)

    if "rgb" in fields:
        rgb_u32 = rec["rgb"].view(np.uint32) if rec["rgb"].dtype == np.float32 else rec["rgb"].astype(np.uint32)
        inten = _inv_intensity(rgb_u32)
    elif "intensity" in fields:
        inten = rec["intensity"].astype(np.float32)
    else:
        inten = np.zeros(points, dtype=np.float32)

    return np.column_stack([rec["x"], rec["y"], rec["z"], inten]).astype(np.float32)


def init_context(context):
    context.user_data.detector = Detector(Config())


def handler(context, event):
    body = event.body if isinstance(event.body, dict) else json.loads(event.body)
    threshold = float(body.get("threshold", 0.1))
    pcd_bytes = base64.b64decode(body["image"])
    points = parse_pcd(pcd_bytes)
    boxes = context.user_data.detector.detect(points)

    results = []
    for b in boxes:
        if b["score"] < threshold:
            continue
        results.append({
            "type": "cuboid",
            "label": VF_NAMES[b["label"]],
            "confidence": f"{b['score']:.4f}",
            "points": [
                float(b["x"]), float(b["y"]), float(b["z"]),
                0.0, 0.0, float(b["yaw"]),
                float(b["length"]), float(b["width"]), float(b["height"]),
                0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
            ],
        })

    return context.Response(
        body=json.dumps(results),
        content_type="application/json",
        status_code=200,
    )
