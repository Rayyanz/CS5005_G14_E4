"""Non-overlapping LZ77 encoder for CS5005 E4 (see FORMAT.md).

Lead: Student 2 (Hamza Mahmood, 25I-7810).

At cursor p, every offset d with 1 <= d <= min(W, p) is tried (naive search,
no index structure). The match length is capped at min(L, d, n - p); the cap
length <= d forbids overlap. The longest match wins; because offsets are tried
in increasing order and only a strictly longer match replaces the best, ties go
to the smallest offset. A best length below MIN_MATCH = 2 gives the literal
(0, 0, data[p]) and the cursor advances by one byte. Otherwise the token is
(d, length, next_byte); the cursor advances by length + 1, or by length when the
match reaches the end of the input (then next_byte is None / JSON null).

Work counters (stated rule, applied to every case):
  byte_comparisons  = evaluations of data[p + k] == data[p - d + k]. A candidate
                      stopped by a mismatch costs (matched + 1); one stopped by
                      its cap costs exactly cap comparisons.
  candidate_offsets = number of offsets d tried = sum over tokens of min(W, p).
There is no early exit when a candidate reaches the cap: the search is naive.
"""

MIN_MATCH = 2


def encode_lz77(data, W=64, L=32, trace=None):
    """Return (tokens, stats); tokens are [offset, length, next_byte_or_None]."""
    data = bytes(data)
    n = len(data)
    tokens = []
    comparisons = 0
    candidates = 0
    p = 0
    while p < n:
        best_len, best_d = 0, 0
        token_cmp = 0
        for d in range(1, min(W, p) + 1):
            candidates += 1
            cap = min(L, d, n - p)
            k = 0
            while k < cap:
                token_cmp += 1
                if data[p + k] != data[p - d + k]:
                    break
                k += 1
            if k > best_len:                 # strict: keeps the smallest d on ties
                best_len, best_d = k, d
        comparisons += token_cmp
        start = p
        if best_len < MIN_MATCH:
            tok = [0, 0, data[p]]
            p += 1
        else:
            p += best_len
            if p < n:
                tok = [best_d, best_len, data[p]]
                p += 1
            else:
                tok = [best_d, best_len, None]
        tokens.append(tok)
        if trace is not None:
            kind = "literal" if tok[1] == 0 else "match"
            trace.append(f"token {len(tokens):>4}: p={start:<6} window={min(W, start):>2} "
                         f"best_len={best_len:>2} best_d={best_d:>2} -> {kind:<7} "
                         f"({tok[0]},{tok[1]},{'null' if tok[2] is None else tok[2]}) "
                         f"cmp={token_cmp} next_p={p}")
    return tokens, _stats(tokens, comparisons, candidates)


def _stats(tokens, comparisons, candidates):
    lengths, offsets = {}, {}
    literals = 0
    for off, ln, _ in tokens:
        if ln == 0:
            literals += 1
        else:
            lengths[ln] = lengths.get(ln, 0) + 1
            offsets[off] = offsets.get(off, 0) + 1
    matches = len(tokens) - literals
    matched_bytes = sum(k * v for k, v in lengths.items())
    return {
        "byte_comparisons": comparisons,
        "candidate_offsets": candidates,
        "token_count": len(tokens),
        "literal_tokens": literals,
        "match_tokens": matches,
        "final_token_without_next_byte": int(bool(tokens) and tokens[-1][2] is None),
        "matched_bytes": matched_bytes,
        "mean_match_length": (matched_bytes / matches) if matches else 0.0,
        "match_length_histogram": {str(k): lengths[k] for k in sorted(lengths)},
        "offset_histogram": {str(k): offsets[k] for k in sorted(offsets)},
    }
