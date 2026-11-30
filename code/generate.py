"""Generate and save every E4 input file, data/manifest.csv and
data/generation_settings.json.  Joint work (Students 1 and 2).

Usage (from the ZIP root):  python code/generate.py

Each input's construction metadata ("segments") is saved alongside it.
A segment is [period b, length S]: the segment is one block of b pairwise
distinct byte values repeated (the last copy may be cut short). A run is a
segment with b = 1. Consecutive segments use disjoint byte values. code/predict.py
uses only this metadata (never encoder output) to derive the predictions.
"""
import csv
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_DIR = os.path.join(ROOT, "data", "inputs")
W, L, RLE_MAX = 64, 32, 255
SIZES = [1024, 4096, 16384]
WR_ALPHABET = bytes(range(ord("a"), ord("p") + 1))       # 16 symbols a..p
WR_SEEDS = [1, 2, 3, 4, 5]                              # seed 1 = core instance

LONG_RUNS = {
    1024: [300, 40, 520, 164],
    4096: [700, 90, 1200, 30, 1500, 576],
    16384: [3000, 200, 5000, 64, 4000, 1500, 2620],
}
RB_PERIODS = [4, 6, 8, 12, 16, 24, 32]   # all <= L, so reuse distances stay <= W
RB_SEGMENT = 96                          # bytes per segment (>= W: no cross-segment source)
RB_SEEDS = {1024: 11, 4096: 12, 16384: 13}


def periodic(block, length):
    reps = -(-length // len(block))
    return (block * reps)[:length]


def long_runs(n):
    runs = LONG_RUNS[n]
    assert sum(runs) == n
    data = b"".join(bytes([0x41 + i]) * r for i, r in enumerate(runs))
    return data, [[1, r] for r in runs]


def repeated_blocks(n, seed):
    rng = random.Random(seed)
    out, segs, prev = bytearray(), [], set()
    i = 0
    while len(out) < n:
        b = RB_PERIODS[i % len(RB_PERIODS)]
        pool = [v for v in range(256) if v not in prev]
        block = bytes(rng.sample(pool, b))
        s = min(RB_SEGMENT, n - len(out))
        out += periodic(block, s)
        segs.append([b, s])
        prev = set(block)
        i += 1
    return bytes(out), segs


def weak(n, seed):
    rng = random.Random(seed)
    return bytes(rng.choice(WR_ALPHABET) for _ in range(n))


def short_runs(n, seed):
    rng = random.Random(seed)
    out, segs, prev = bytearray(), [], -1
    while len(out) < n:
        r = min(rng.randint(1, 3), n - len(out))
        v = rng.choice([x for x in range(256) if x != prev])
        out += bytes([v]) * r
        segs.append([1, r])
        prev = v
    return bytes(out), segs


def distinct_block_repeat(n, period, seed):
    rng = random.Random(seed)
    block = bytes(rng.sample(range(256), period))
    return periodic(block, n), [[period, n]]


def build_cases():
    """Return list of case dicts (case_id, family, size, data, params, seed, segments)."""
    cases = []

    def add(cid, fam, size, data, params, seed=None, segs=None, exact=True):
        cases.append(dict(case_id=cid, family=fam, size=size, data=data,
                          params=params, seed=seed, segments=segs,
                          lz77_model_exact=exact and segs is not None))

    for n in SIZES:
        d, s = long_runs(n)
        add(f"LR_{n}", "long_runs", n, d,
            f"runs={'|'.join(map(str, LONG_RUNS[n]))};bytes=A,B,C..", segs=s)
    for n in SIZES:
        d, s = repeated_blocks(n, RB_SEEDS[n])
        add(f"RB_{n}", "repeated_blocks", n, d,
            f"periods={'|'.join(map(str, RB_PERIODS))} cycled;segment={RB_SEGMENT}B;"
            f"distinct bytes per block;neighbour segments disjoint", RB_SEEDS[n], s)
    for n in SIZES:
        for sd in WR_SEEDS:
            cid = f"WR_{n}" if sd == 1 else f"WR_{n}_S{sd}"
            add(cid, "weak_repetition" if sd == 1 else "weak_repetition_extra", n,
                weak(n, sd), "alphabet=a..p (16 symbols);uniform", sd)
    # worked examples (both methods traced by hand)
    add("WK_RUN", "worked_run", 300, b"A" * 300, "300 x 'A'", segs=[[1, 300]])
    add("WK_BLK", "worked_block", 18, b"uvwxyz" * 3, "'uvwxyz' x 3", segs=[[6, 18]])
    # challenge cases
    d, s = distinct_block_repeat(4096, 64, 64)
    add("CH_D64", "challenge_distance", 4096, d, "64 distinct bytes repeated;distance 64 = W (control)", 64, s)
    d, s = distinct_block_repeat(4096, 65, 65)
    add("CH_D65", "challenge_distance", 4096, d, "65 distinct bytes repeated;distance 65 > W", 65, s)
    d, s = short_runs(4096, 7)
    add("CH_SR", "challenge_short_runs", 4096, d, "runs of length uniform 1..3;random byte != previous",
        7, s, exact=False)
    add("CH_HDR16", "challenge_header", 16, b"abcd" * 4, "'abcd' x 4 (short input header cost)", segs=[[4, 16]])
    # edge checks (not core size conditions)
    add("EDGE_EMPTY", "edge_check", 0, b"", "empty input", segs=[])
    add("EDGE_ONE", "edge_check", 1, b"Z", "single byte", segs=[[1, 1]])
    return cases


def main():
    os.makedirs(INPUT_DIR, exist_ok=True)
    cases = build_cases()
    settings = {"W": W, "L": L, "rle_max_count": RLE_MAX, "cases": {}}
    with open(os.path.join(ROOT, "data", "manifest.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "family", "size_or_setting", "input_file", "parameters", "seed"])
        for c in cases:
            rel = f"data/inputs/{c['case_id']}.bin"
            with open(os.path.join(ROOT, rel), "wb") as g:
                g.write(c["data"])
            params = f"n={c['size']};{c['params']};W={W};L={L};rle_max={RLE_MAX}"
            w.writerow([c["case_id"], c["family"], c["size"], rel, params,
                        "" if c["seed"] is None else c["seed"]])
            settings["cases"][c["case_id"]] = {
                "family": c["family"], "n": c["size"], "input_file": rel,
                "description": c["params"], "seed": c["seed"],
                "segments": c["segments"], "lz77_model_exact": c["lz77_model_exact"]}
    with open(os.path.join(ROOT, "data", "generation_settings.json"), "w") as f:
        json.dump(settings, f, indent=1)
    print(f"wrote {len(cases)} inputs")


if __name__ == "__main__":
    main()
