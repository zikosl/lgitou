"""Could bge-m3 run on this machine? (queue 0008, S1)

    py -3.12 -S scripts/venv_run.py scripts.measure_text_model

Nothing is downloaded. The encoder of bge-m3 (XLM-RoBERTa large: 24 layers of
1024, 16 heads, 4096) costs the same time whatever its weights are, so a few of
its layers are built with random weights, timed, and scaled up. Memory is counted
from the number of parameters. Both are ESTIMATES: the real model adds the memory
of its tokenizer and of the library that loads it.
"""

import ctypes
import os
import shutil
import statistics
import time

LAYERS, WIDTH, HEADS, INNER = 24, 1024, 16, 4096
WORDS, POSITIONS = 250_002, 8_194
# Layers really built and timed.
BUILT = 4
RUNS = 15
# Tokens: a search of a few words, then titles of offers indexed together.
CASES = (("one search (1 x 16 tokens)", 1, 16), ("32 titles (32 x 48 tokens)", 32, 48))


def parameters() -> int:
    layer = 4 * (WIDTH * WIDTH + WIDTH) + 2 * WIDTH * INNER + INNER + WIDTH + 4 * WIDTH
    return LAYERS * layer + (WORDS + POSITIONS) * WIDTH


def free_memory_gb() -> float | None:
    if os.name != "nt":
        return None

    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
            (name, ctypes.c_ulonglong)
            for name in (
                "total", "free", "total_page", "free_page", "total_virtual",
                "free_virtual", "extended",
            )
        ]

    status = Status()
    status.length = ctypes.sizeof(Status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.free / 2**30


def main() -> int:
    import torch

    count = parameters()
    print(f"parameters: {count / 1e6:.0f} M")
    for name, size in (("fp32", 4), ("fp16", 2), ("int8", 1)):
        print(f"weights in memory, {name}: {count * size / 2**30:.2f} GB")
    free = free_memory_gb()
    if free is not None:
        print(f"free memory now: {free:.2f} GB")
    print(f"free disk now: {shutil.disk_usage('.').free / 2**30:.2f} GB")

    torch.manual_seed(0)
    layer = torch.nn.TransformerEncoderLayer(
        WIDTH, HEADS, INNER, activation="gelu", batch_first=True
    )
    encoder = torch.nn.TransformerEncoder(
        layer, BUILT, enable_nested_tensor=False
    ).eval()
    print(f"threads: {torch.get_num_threads()}")
    for name, batch, tokens in CASES:
        values = torch.randn(batch, tokens, WIDTH)
        times = []
        with torch.inference_mode():
            encoder(values)  # first call: warm up
            for _ in range(RUNS if batch == 1 else 5):
                start = time.perf_counter()
                encoder(values)
                times.append(time.perf_counter() - start)
        full = statistics.median(times) * LAYERS / BUILT
        print(
            f"{name}: about {full * 1000:.0f} ms for {LAYERS} layers "
            f"(worst run {max(times) * LAYERS / BUILT * 1000:.0f} ms)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
