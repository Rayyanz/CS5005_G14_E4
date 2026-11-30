"""Run both encoders on every saved input listed in data/manifest.csv.  Joint work.

Usage (from the ZIP root):  python code/run_all.py

Writes
  results/outputs/<case_id>_<method>.json   complete token streams + settings + stats
  results/measurements.csv                  one row per numeric observation
  results/structure.csv                     run-length / match-length / offset distributions
  results/traces/<case_id>_<method>.txt     token-by-token logs (worked, challenge, edge cases)
Modeled size uses the supplied counters bits_rle / bits_lz77 (codecs_supplied.py).
Decoding and verification are NOT done here (see check_all.py), so they stay outside
the encoder work counters. No timing is reported.
"""
import csv
import json
import os

from codecs_supplied import bits_lz77, bits_rle
from lz77 import encode_lz77
from rle import encode_rle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, L = 64, 32
TRACE_PREFIXES = ("WK_", "CH_HDR", "EDGE_")
HEADER_BITS = 32

RLE_METRICS = [("token_count", "tokens"), ("byte_comparisons", "byte comparisons"),
               ("maximal_run_count", "runs"), ("split_runs", "runs"),
               ("extra_tokens_from_splitting", "tokens"), ("max_run_length", "bytes")]
LZ_METRICS = [("token_count", "tokens"), ("byte_comparisons", "byte comparisons"),
              ("candidate_offsets", "offsets"), ("literal_tokens", "tokens"),
              ("match_tokens", "tokens"), ("matched_bytes", "bytes"),
              ("mean_match_length", "bytes"),
              ("final_token_without_next_byte", "tokens")]


def read_manifest():
    with open(os.path.join(ROOT, "data", "manifest.csv"), newline="") as f:
        return list(csv.DictReader(f))


def run_case(case_id, data):
    n = len(data)
    want_trace = case_id.startswith(TRACE_PREFIXES)
    results = {}
    for method in ("rle", "lz77"):
        trace = [] if want_trace else None
        if method == "rle":
            tokens, stats = encode_rle(data, trace)
            bits = bits_rle(tokens, n)
            settings = {"max_count": 255}
        else:
            tokens, stats = encode_lz77(data, W, L, trace)
            bits = bits_lz77(tokens, n, W, L)
            settings = {"W": W, "L": L, "min_match": 2}
        out = {"case_id": case_id, "method": method, "n": n, "settings": settings,
               "modeled_bits": bits,
               "ratio": (bits / (8 * n)) if n else None,
               "token_format": "[byte,count]" if method == "rle"
               else "[offset,length,next_byte|null]",
               "tokens": tokens, "stats": stats}
        with open(os.path.join(ROOT, "results", "outputs", f"{case_id}_{method}.json"), "w") as f:
            json.dump(out, f, separators=(",", ":"))
        if trace is not None:
            with open(os.path.join(ROOT, "results", "traces", f"{case_id}_{method}.txt"), "w") as f:
                f.write(f"{case_id} {method} n={n} settings={settings}\n")
                f.write("\n".join(trace) + "\n")
                f.write(f"tokens={len(tokens)} modeled_bits={bits} "
                        f"(32-bit header + {bits - HEADER_BITS} token bits)\n")
        results[method] = out
    return results


def main():
    meas, struct = [], []
    for row in read_manifest():
        cid = row["case_id"]
        with open(os.path.join(ROOT, row["input_file"]), "rb") as f:
            data = f.read()
        res = run_case(cid, data)
        n = len(data)
        for method, out in res.items():
            st = out["stats"]
            meas.append([cid, method, "modeled_bits", out["modeled_bits"], "bits", ""])
            meas.append([cid, method, "token_bits_excluding_header",
                         out["modeled_bits"] - HEADER_BITS, "bits", ""])
            if n:
                meas.append([cid, method, "compression_ratio", f"{out['ratio']:.6f}",
                             "modeled bits / (8n original bits)", ""])
                meas.append([cid, method, "header_share", f"{HEADER_BITS / out['modeled_bits']:.6f}",
                             "fraction of modeled bits", ""])
                meas.append([cid, method, "comparisons_per_input_byte",
                             f"{st['byte_comparisons'] / n:.6f}", "byte comparisons per byte", ""])
            for key, unit in (RLE_METRICS if method == "rle" else LZ_METRICS):
                v = st[key]
                meas.append([cid, method, key, f"{v:.6f}" if isinstance(v, float) else v, unit, ""])
            hists = ([("run_length", st["run_length_histogram"])] if method == "rle" else
                     [("match_length", st["match_length_histogram"]),
                      ("offset", st["offset_histogram"])])
            for kind, h in hists:
                for value, count in h.items():
                    struct.append([cid, method, kind, value, count])
        print(f"{cid:<14} n={n:<6} rle={res['rle']['modeled_bits']:<7} "
              f"lz77={res['lz77']['modeled_bits']}")
    with open(os.path.join(ROOT, "results", "measurements.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "method", "metric", "value", "unit", "repeat"])
        w.writerows(meas)
    with open(os.path.join(ROOT, "results", "structure.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "method", "kind", "value", "count"])
        w.writerows(struct)


if __name__ == "__main__":
    main()
