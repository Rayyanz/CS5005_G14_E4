"""Analytic predictions from the construction metadata only.
RLE part: Student 1 (rle_from_segments). LZ77 part: Student 2 (lz77_from_segments).

Usage (from the ZIP root):  python code/predict.py   (after run_all.py, to add measured values)

Inputs are described by segments [b, S] (see generate.py): a block of b pairwise
distinct bytes repeated over S bytes. The exact LZ77 model needs that no source
byte inside the window ever equals the current byte unless it lies in the same
segment at a multiple of b. RB guarantees this with disjoint neighbouring segments
of 96 >= W bytes; LR guarantees it because every run uses a different byte value
(so short LR runs, e.g. 30 bytes, are still exact).

RLE (Student 1).  Inside a segment with b >= 2 every byte differs from its
neighbour, so each byte is its own run; a b = 1 segment is one maximal run of S.
    tokens = sum_{b=1} ceil(S/255) + sum_{b>=2} S,   bits = 32 + 16 * tokens
    byte_comparisons = n - 1                         (independent of the runs)

LZ77 (Student 2).  At cursor p, with q = bytes of the current segment already
seen and r = bytes of the segment remaining, a source byte equals data[p] only
when d <= q and b divides d. Non-overlap forces length <= d, so
    best length = min(L, D, r),  D = largest multiple of b <= min(q, W).
The token is a literal when this is < 2. Work per token: every tried d costs one
mismatching comparison, except a periodic source d, which costs min(L,d,n-p,r)
plus one if the match is stopped by the segment end.
This recurrence is evaluated over p using only (b, S) - it never reads the bytes.

Weak repetition (random over k = 16 symbols): RLE expected tokens
1 + (n - 1)(1 - 1/k). LZ77: at most 32 + 22 n bits (all literals), and an
estimate of the literal fraction of tokens: a given offset gives a 2-byte match
with probability 1/k^2 = 1/256, so a cursor with a full window finds none among
64 offsets with probability (1 - 1/256)^64 ~ 0.78 (independence assumed).
"""
import csv
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, L = 64, 32
TOK_LZ_BASE = 1 + 7 + 6     # flag + width(65) + width(33)


def rle_from_segments(segs, n):
    tokens = sum(math.ceil(s / 255) if b == 1 else s for b, s in segs)
    return {"token_count": tokens, "modeled_bits": 32 + 16 * tokens,
            "byte_comparisons": max(n - 1, 0),
            "split_runs": sum(1 for b, s in segs if b == 1 and s > 255)}


def lz77_from_segments(segs, n, W=W, L=L):
    bounds, pos = [], 0
    for b, s in segs:
        bounds.append((pos, pos + s, b))
        pos += s
    p, si = 0, 0
    tokens = with_next = cmp = cand = matched = 0
    while p < n:
        while bounds[si][1] <= p:
            si += 1
        start, end, b = bounds[si]
        q, r = p - start, end - p
        m = min(W, p)
        cand += m
        for d in range(1, m + 1):
            if d <= q and d % b == 0:
                e = min(L, d, n - p)
                k = min(e, r)
                cmp += k + (1 if k < e else 0)
            else:
                cmp += 1
        D = (min(q, W) // b) * b
        ln = min(L, D, r)
        tokens += 1
        if ln < 2:
            p += 1
            with_next += 1
        else:
            matched += ln
            p += ln
            if p < n:
                p += 1
                with_next += 1
    bits = 32 + tokens * TOK_LZ_BASE + 8 * with_next
    return {"token_count": tokens, "modeled_bits": bits, "byte_comparisons": cmp,
            "candidate_offsets": cand, "matched_bytes": matched}


def main():
    with open(os.path.join(ROOT, "data", "generation_settings.json")) as f:
        cases = json.load(f)["cases"]
    measured = {}
    mpath = os.path.join(ROOT, "results", "measurements.csv")
    if os.path.exists(mpath):
        with open(mpath, newline="") as f:
            for r in csv.DictReader(f):
                measured[(r["case_id"], r["method"], r["metric"])] = r["value"]
    rows = []
    for cid, c in cases.items():
        n, segs = c["n"], c["segments"]
        preds = []
        if segs is not None:
            for k, v in rle_from_segments(segs, n).items():
                preds.append(("rle", k, v, "exact model from run lengths"))
            basis = ("exact model (periodic segments, disjoint neighbours)" if c["lz77_model_exact"]
                     else "approximate model: assumes no match across runs")
            for k, v in lz77_from_segments(segs, n).items():
                preds.append(("lz77", k, v, basis))
        else:   # weak repetition: k = 16 uniform symbols
            exp_t = 1 + (n - 1) * (1 - 1 / 16)
            preds.append(("rle", "token_count", round(exp_t, 1), "expected value, k=16 uniform"))
            preds.append(("rle", "modeled_bits", round(32 + 16 * exp_t, 1), "expected value, k=16 uniform"))
            preds.append(("rle", "byte_comparisons", n - 1, "exact: n-1"))
            preds.append(("lz77", "modeled_bits", 32 + 22 * n, "upper bound: all literals"))
            preds.append(("lz77", "candidate_offsets", sum(min(W, p) for p in range(n)),
                          "upper bound: one token per byte"))
            preds.append(("lz77", "literal_fraction", round((1 - 1 / 256) ** W, 3),
                          "estimate: no 2-byte match among W offsets"))
            lit, tok = measured.get((cid, "lz77", "literal_tokens")), measured.get((cid, "lz77", "token_count"))
            if lit and tok:
                measured[(cid, "lz77", "literal_fraction")] = f"{float(lit) / float(tok):.3f}"
        for method, metric, pv, basis in preds:
            mv = measured.get((cid, method, metric), "")
            diff = ""
            if mv != "":
                diff = f"{float(mv) - float(pv):g}"
            rows.append([cid, method, metric, pv, mv, diff, basis])
    with open(os.path.join(ROOT, "results", "predictions.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "method", "metric", "predicted", "measured", "measured_minus_predicted", "basis"])
        w.writerows(rows)
    exact = [r for r in rows if r[6].startswith("exact model") and r[4] != ""]
    off = [r for r in exact if float(r[5]) != 0]
    non_edge = [r for r in exact if not r[0].startswith("EDGE_")]
    print(f"{len(rows)} predictions; {len(exact)} exact-model rows "
          f"({len(non_edge)} excluding edge inputs), {len(off)} disagree")
    for r in off:
        print("  DISAGREE", r)


if __name__ == "__main__":
    main()
