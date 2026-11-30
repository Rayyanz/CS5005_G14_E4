"""Run-length encoder for CS5005 E4 (course RLE variant, see FORMAT.md).

Lead: Student 1 (Muhammad Rayyan, 26I-7827).

Token model: (byte, count) with 1 <= count <= MAX_COUNT = 255.
Maximal single-byte runs are emitted; a run longer than 255 is split into
consecutive chunks of 255 followed by one shorter remainder chunk.

Work counter (stated rule, applied to every case):
  byte_comparisons = number of evaluations of data[i] == current_run_byte.
  The scan compares every byte after the first exactly once, so the count is
  n - 1 for n >= 1 and 0 for n == 0. The count does not depend on runs.
"""

MAX_COUNT = 255


def encode_rle(data, trace=None):
    """Encode bytes as maximal (byte, count) runs.

    Returns (tokens, stats). tokens is a list of [byte, count] pairs.
    If trace is a list, one human-readable line per emitted token is appended.
    Trace recording does not change the counters.
    """
    data = bytes(data)
    n = len(data)
    tokens = []
    comparisons = 0
    maximal_runs = []          # lengths of maximal runs before splitting
    if n == 0:
        return tokens, _stats(tokens, comparisons, maximal_runs)

    value = data[0]
    run_len = 1                # length of the current maximal run so far
    chunk = 1                  # count inside the current (not yet emitted) chunk

    def emit(v, c, start, split):
        tokens.append([v, c])
        if trace is not None:
            trace.append(f"token {len(tokens):>4}: start={start:<6} byte={v:>3} "
                         f"count={c:>3}  {'(split chunk)' if split else ''}".rstrip())

    chunk_start = 0
    for i in range(1, n):
        comparisons += 1
        if data[i] == value:
            run_len += 1
            if chunk == MAX_COUNT:
                emit(value, chunk, chunk_start, True)   # full chunk of a long run
                chunk = 1
                chunk_start = i
            else:
                chunk += 1
        else:
            emit(value, chunk, chunk_start, run_len > MAX_COUNT)
            maximal_runs.append(run_len)
            value = data[i]
            run_len = 1
            chunk = 1
            chunk_start = i
    emit(value, chunk, chunk_start, run_len > MAX_COUNT)
    maximal_runs.append(run_len)
    return tokens, _stats(tokens, comparisons, maximal_runs)


def _stats(tokens, comparisons, maximal_runs):
    hist = {}
    for r in maximal_runs:
        hist[r] = hist.get(r, 0) + 1
    split_runs = sum(1 for r in maximal_runs if r > MAX_COUNT)
    return {
        "byte_comparisons": comparisons,
        "token_count": len(tokens),
        "maximal_run_count": len(maximal_runs),
        "split_runs": split_runs,                       # runs longer than 255
        "extra_tokens_from_splitting": len(tokens) - len(maximal_runs),
        "max_run_length": max(maximal_runs) if maximal_runs else 0,
        "run_length_histogram": {str(k): hist[k] for k in sorted(hist)},
    }
