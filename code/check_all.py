"""Verify every saved output; writes results/checks.csv and results/summary_table.csv.
Joint work; check_rle_rules: Student 1; check_lz77_rules, best_match_bruteforce: Student 2.

Usage (from the ZIP root):  python code/check_all.py      (after run_all.py)

Checks, all outside the encoders' work counters:
  input/family_properties   the saved .bin matches its family definition and metadata
  */decode_roundtrip        supplied decoder (codecs_supplied.py) reproduces every byte
  */modeled_bits_recount    independent field-width recount == supplied counter == saved value
  rle/maximal_runs_and_split counts in 1..255; a token repeats the previous byte only
                            when the previous chunk is full (255) -> runs are maximal
  lz77/longest_match_rule   brute force (slice comparison, written separately from the
                            encoder) re-derives every token: longest non-overlapping match,
                            smallest offset on ties, literal when best < 2, correct next byte
The script exits with status 1 if any check fails.
"""
import csv
import json
import math
import os
import sys

from codecs_supplied import bits_lz77, bits_rle, decode_lz77, decode_rle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def runs_of(data):
    out = []
    for b in data:
        if out and out[-1][0] == b:
            out[-1][1] += 1
        else:
            out.append([b, 1])
    return out


def check_family(cid, fam, data, meta):
    n = len(data)
    if n != meta["n"]:
        return False, f"length {n} != declared {meta['n']}"
    segs = meta["segments"]
    if segs is not None:                       # rebuild from metadata and compare
        pos, rebuilt_ok, prev_vals = 0, True, set()
        for b, s in segs:
            seg = data[pos:pos + s]
            block = seg[:b]
            if len(set(block)) != len(block) or any(seg[i] != seg[i - b] for i in range(b, len(seg))):
                rebuilt_ok = False
            if fam != "challenge_short_runs" and set(block) & prev_vals:
                rebuilt_ok = False
            prev_vals = set(block)
            pos += s
        if pos != n or not rebuilt_ok:
            return False, "segment metadata does not describe the file"
    r = runs_of(data)
    maxrun = max((c for _, c in r), default=0)
    if fam == "long_runs":
        ok = maxrun > 255 and len(r) <= 8 and len({v for v, _ in r}) == len(r)
        return ok, f"{len(r)} runs; longest {maxrun}; runs>255: {sum(c > 255 for _, c in r)}; byte values distinct per run"
    if fam == "repeated_blocks":
        ok = maxrun == 1 and all(b <= 32 for b, _ in segs)
        return ok, f"max run {maxrun}; periods {sorted({b for b, _ in segs})} all <= L=32 <= W=64"
    if fam.startswith("weak_repetition"):
        ok = set(data) <= set(range(ord('a'), ord('p') + 1))
        return ok, f"{len(set(data))} distinct symbols within declared alphabet a..p; max run {maxrun}"
    if fam == "challenge_distance":
        b = segs[0][0]
        return maxrun == 1, f"period {b} with {b} distinct bytes; nearest repeat distance {b}; max run {maxrun}"
    if fam == "challenge_short_runs":
        return maxrun <= 3, f"{len(r)} runs; max run {maxrun}"
    return True, f"n={n}; matches declared construction"


def width(c):
    return max(1, math.ceil(math.log2(c)))


def recount_bits(method, tokens, W, L):
    if method == "rle":
        return 32 + len(tokens) * (8 + 8)
    per = 1 + width(W + 1) + width(L + 1)
    return 32 + sum(per + (8 if t[2] is not None else 0) for t in tokens)


def check_rle_rules(tokens):
    for i, (v, c) in enumerate(tokens):
        if not 1 <= c <= 255:
            return False, f"token {i}: count {c} outside 1..255"
        if i and tokens[i - 1][0] == v and tokens[i - 1][1] != 255:
            return False, f"token {i}: same byte as previous non-full chunk (run not maximal)"
    split = sum(1 for i in range(1, len(tokens)) if tokens[i - 1][0] == tokens[i][0])
    return True, f"{len(tokens)} tokens; counts 1..255; {split} continuation chunks only after full 255 chunks"


def best_match_bruteforce(data, p, W, L):
    n = len(data)
    best_len, best_d = 0, 0
    for d in range(1, min(W, p) + 1):
        cap = min(L, d, n - p)
        k = cap
        while k > 0 and data[p:p + k] != data[p - d:p - d + k]:
            k -= 1
        if k > best_len:
            best_len, best_d = k, d
    return best_len, best_d


def check_lz77_rules(data, tokens, W, L):
    p, n = 0, len(data)
    for i, (off, ln, nb) in enumerate(tokens):
        bl, bd = best_match_bruteforce(data, p, W, L)
        if bl < 2:
            if (off, ln, nb) != (0, 0, data[p]):
                return False, f"token {i} at p={p}: expected literal ({data[p]})"
            p += 1
            continue
        exp_nb = data[p + bl] if p + bl < n else None
        if (off, ln, nb) != (bd, bl, exp_nb):
            return False, f"token {i} at p={p}: got ({off},{ln},{nb}) expected ({bd},{bl},{exp_nb})"
        p += bl + (1 if exp_nb is not None else 0)
    if p != n:
        return False, f"tokens consume {p} bytes, input has {n}"
    return True, f"all {len(tokens)} tokens equal brute-force longest/smallest-offset choice"


def main():
    with open(os.path.join(ROOT, "data", "generation_settings.json")) as f:
        settings = json.load(f)
    with open(os.path.join(ROOT, "data", "manifest.csv"), newline="") as f:
        manifest = list(csv.DictReader(f))
    rows, failures = [], 0

    def add(cid, method, check, ok, details):
        nonlocal failures
        failures += not ok
        rows.append([cid, method, check, "true" if ok else "false", details])

    for m in manifest:
        cid = m["case_id"]
        with open(os.path.join(ROOT, m["input_file"]), "rb") as f:
            data = f.read()
        ok, det = check_family(cid, m["family"], data, settings["cases"][cid])
        add(cid, "input", "family_properties", ok, det)
        for method in ("rle", "lz77"):
            with open(os.path.join(ROOT, "results", "outputs", f"{cid}_{method}.json")) as f:
                out = json.load(f)
            toks, n = out["tokens"], out["n"]
            W, L = out["settings"].get("W", 64), out["settings"].get("L", 32)
            try:
                dec = decode_rle(toks, n) if method == "rle" else decode_lz77(toks, n, W, L)
                if dec == data:
                    add(cid, method, "decode_roundtrip", True, f"supplied decoder reproduced all {n} bytes exactly")
                else:
                    first = next((i for i in range(min(len(dec), n)) if dec[i] != data[i]), min(len(dec), n))
                    add(cid, method, "decode_roundtrip", False, f"first differing byte at index {first}")
            except ValueError as e:
                add(cid, method, "decode_roundtrip", False, f"supplied decoder rejected stream: {e}")
            sup = bits_rle(toks, n) if method == "rle" else bits_lz77(toks, n, W, L)
            mine = recount_bits(method, toks, W, L)
            add(cid, method, "modeled_bits_recount", sup == mine == out["modeled_bits"],
                f"independent recount {mine}; supplied counter {sup}; saved {out['modeled_bits']}")
            if method == "rle":
                ok, det = check_rle_rules(toks)
                add(cid, method, "maximal_runs_and_split", ok, det)
            else:
                ok, det = check_lz77_rules(data, toks, W, L)
                add(cid, method, "longest_match_rule", ok, det)

    with open(os.path.join(ROOT, "results", "checks.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "method", "check", "passed", "details"])
        w.writerows(rows)
    write_summary(manifest, rows)
    print(f"{len(rows)} checks, {failures} failed")
    sys.exit(1 if failures else 0)


def write_summary(manifest, check_rows):
    """Case-linked table of modeled size, parsing work and decoder outcome (brief, E4 p.2)."""
    meas = {}
    with open(os.path.join(ROOT, "results", "measurements.csv"), newline="") as f:
        for r in csv.DictReader(f):
            meas[(r["case_id"], r["method"], r["metric"])] = r["value"]
    decoded = {(r[0], r[1]): r[3] for r in check_rows if r[2] == "decode_roundtrip"}
    cols = ["token_count", "modeled_bits", "compression_ratio", "byte_comparisons"]
    with open(os.path.join(ROOT, "results", "summary_table.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "family", "n", "method"] + cols + ["decoder_roundtrip_passed"])
        for m in manifest:
            for method in ("rle", "lz77"):
                key = (m["case_id"], method)
                w.writerow([m["case_id"], m["family"], m["size_or_setting"], method]
                           + [meas.get(key + (c,), "") for c in cols] + [decoded.get(key, "")])


if __name__ == "__main__":
    main()
