"""Reads the text of one page image with RapidOCR, in a process of its own: see ADR 0031.

It has no check of who asks. On this computer it listens to this computer only, and online Google
Cloud Run lets only Suro's server in.
"""

import os
import threading

# ONNX Runtime sends events about its use to Microsoft, unless this is set before it loads.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"

import cv2
import numpy as np
from rapidocr import RapidOCR
from rapidocr.utils.output import RapidOCROutput
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

SIZE_LIMIT = 10 * 1024 * 1024
# With more threads than cores, the threads wait for each other: 90 s for a page, and not 9 s.
THREADS = int(os.environ.get("OCR_THREADS", "1"))

cv2.setNumThreads(THREADS)
engine = RapidOCR(
    params={
        "Global.log_level": "error",
        "EngineConfig.onnxruntime.intra_op_num_threads": THREADS,
        "EngineConfig.onnxruntime.inter_op_num_threads": 1,
    }
)
# One page at a time, because each one needs up to 0.7 GB.
one_at_a_time = threading.Lock()


def read(image: np.ndarray) -> dict[str, str | float | list[list[float]]]:
    """The lines of the page, how sure the model is, and the place of each line.

    The confidence is from 0 to 1, by the length of each line. A place is the left, top, right, and
    bottom of the line, as parts of the image from 0 to 1.
    """
    with one_at_a_time:
        result = engine(image)
    # The engine can also return only a part of the work, which these parameters never ask for.
    assert isinstance(result, RapidOCROutput)
    lines = list(result.txts or [])
    scores = list(result.scores or [])
    length = sum(map(len, lines))
    sure = sum(len(line) * score for line, score in zip(lines, scores, strict=True))
    boxes = []
    if result.boxes is not None:
        height, width = image.shape[:2]
        # Four corners for each line, which can lean.
        corners = np.clip(result.boxes / [width, height], 0, 1)
        boxes = np.hstack([corners.min(axis=1), corners.max(axis=1)]).tolist()
    return {
        "text": "\n".join(lines),
        "confidence": float(sure / length) if length else 0.0,
        "boxes": boxes,
    }


async def read_page(request: Request) -> JSONResponse:
    length = request.headers.get("content-length", "")
    if not length.isdigit() or int(length) > SIZE_LIMIT:
        return JSONResponse({"detail": "The image is too large, or its size is missing."}, 413)
    data = np.frombuffer(await request.body(), np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    if image is None:
        return JSONResponse({"detail": "The body is not an image."}, 400)
    return JSONResponse(await run_in_threadpool(read, image))


app = Starlette(routes=[Route("/read", read_page, methods=["POST"])])
