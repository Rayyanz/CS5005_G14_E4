# CS5005 G14 E4 - Runs and repeated blocks in RLE and LZ77

Group G14: Student 1 Muhammad Rayyan (26I-7827), Student 2 Hamza Mahmood (25I-7810).

## Environment

- Python 3.13.5 (any Python 3.10+ works). Standard library only for the algorithms,
  generation, checks and predictions; `matplotlib` (tested 3.10.0) only for `code/plots.py`.
- LaTeX: pdfLaTeX (tested with MiKTeX). Machine: Windows 11, x86-64.
- No timing is reported; all work measures are deterministic operation counts.

## Commands (run from the ZIP root)

```
python code/generate.py     # rewrites data/inputs/*.bin, data/manifest.csv, data/generation_settings.json
python code/run_all.py      # encodes every case with both methods -> results/outputs, measurements.csv, structure.csv, traces
python code/check_all.py    # decodes with the supplied decoders + independent checks -> results/checks.csv, results/summary_table.csv (exit 1 on any failure)
python code/predict.py      # analytic predictions vs measured -> results/predictions.csv
python code/plots.py        # report figures -> report/figures/*.pdf; all plots -> results/plots/*.png + plotted values *.csv
cd report && pdflatex -interaction=nonstopmode -halt-on-error main.tex && pdflatex -interaction=nonstopmode -halt-on-error main.tex
```

Packaging (maintainers, from the repository): `python code/package.py` builds the ZIP and the
report PDF one folder up, then re-verifies them from a fresh extraction.

The saved inputs are the reference data; `generate.py` reproduces them byte for byte.

**Reproduce one report result (worked example WK_RUN):**
`python code/run_all.py` then open `results/traces/WK_RUN_rle.txt` (2 tokens, 64 bits) and
`results/traces/WK_RUN_lz77.txt` (14 tokens, 332 bits); then `python code/predict.py`, which
rewrites `results/predictions.csv`: its `WK_RUN` rows show measured minus predicted = 0.

## Layout

| Path | Contents |
|---|---|
| `code/rle.py` | RLE encoder `encode_rle` and its counters (Student 1) |
| `code/lz77.py` | Non-overlapping LZ77 encoder `encode_lz77` and its counters (Student 2) |
| `code/codecs_supplied.py` | **Supplied by the course, unchanged**: `decode_rle`, `decode_lz77`, `bits_rle`, `bits_lz77`, `width` |
| `code/generate.py` | Input recipes, seeds, manifest (joint) |
| `code/run_all.py` | Runs both encoders on every case, writes outputs/measurements/traces (joint) |
| `code/check_all.py` | Input-family validation, supplied-decoder round trip, bit recount, maximal-run check, brute-force longest-match check (joint) |
| `code/predict.py` | Closed-form/recurrence predictions from construction metadata only (RLE part Student 1, LZ77 part Student 2) |
| `code/plots.py` | Report figures (joint) |
| `data/inputs/<case_id>.bin` | Exact input bytes |
| `data/manifest.csv` | One row per input; `parameters` uses `key=value;...` |
| `data/generation_settings.json` | W, L, per-case seeds and construction `segments` |
| `results/outputs/<case_id>_<method>.json` | Complete token streams and stats |
| `results/measurements.csv` | One row per observation |
| `results/structure.csv` | Distributions: RLE run lengths, LZ77 match lengths and offsets |
| `results/checks.csv` | All verification outcomes |
| `results/summary_table.csv` | One row per case and method: tokens, modeled bits, ratio, byte comparisons, decoder round-trip outcome |
| `results/predictions.csv` | Predicted vs measured values |
| `results/traces/` | Token-by-token logs for WK_*, CH_HDR16, EDGE_* |
| `results/plots/` | PNG copies and the numeric values behind every figure |

## Cases

| Case IDs | Family | Construction |
|---|---|---|
| `LR_1024`, `LR_4096`, `LR_16384` | long_runs | Deterministic runs, e.g. 1024 = 300+40+520+164; distinct byte per run; runs > 255 present |
| `RB_1024`, `RB_4096`, `RB_16384` | repeated_blocks | 96-byte segments, each one block of b distinct bytes repeated, b cycling 4,6,8,12,16,24,32; neighbouring segments use disjoint bytes; no runs longer than 1; seeds 11, 12, 13 |
| `WR_<n>` | weak_repetition (core) | Uniform bytes over `a`..`p` (16 symbols), seed 1 |
| `WR_<n>_S2`..`S5` | weak_repetition_extra | The same recipe with seeds 2-5, so claims about this family do not rest on one random file |
| `WK_RUN`, `WK_BLK` | worked examples | 300 x `A` (run-heavy); `uvwxyz` x 3 (repeated block) |
| `CH_D64`, `CH_D65` | challenge | 64 or 65 distinct bytes repeated to 4096 bytes: reuse distance just inside or outside W |
| `CH_SR` | challenge | Runs of length 1-3 (seed 7): the "RLE for run-heavy data" claim with short runs |
| `CH_HDR16` | challenge | `abcd` x 4: header cost on a short input |
| `EDGE_EMPTY`, `EDGE_ONE` | edge checks | Empty input (header only, ratio undefined) and one byte; not core conditions |

Sizes: 1024, 4096 and 16384 replace the suggested 256, because a 256-byte file cannot
hold "a few long runs, some exceeding 255". The same three sizes are used for every family.

## Methods, labels and output format

- `rle`: maximal runs as `[byte,count]`, count 1..255; runs longer than 255 are split into chunks of 255. Each token is 16 bits.
- `lz77`: `[offset,length,next_byte]`, W = 64, L = 32, minimum match 2, longest match with the smallest offset on a tie, non-overlapping (length <= offset). A literal is `[0,0,byte]`; `next_byte` is `null` only on a final match. Each token is 1+7+6 bits, plus 8 when a byte is present.

Output JSON fields: `case_id`, `method`, `n`, `settings` (everything the supplied decoder
needs), `modeled_bits` (supplied counter, includes the 32-bit header), `ratio` (= modeled_bits/(8n),
`null` for n = 0), `token_format`, `tokens`, `stats`.

### Metrics (measurements.csv; `repeat` blank = deterministic count)

| Metric | Unit | Definition |
|---|---|---|
| `modeled_bits` | bits | Supplied `bits_rle`/`bits_lz77`, including the 32-bit header |
| `token_bits_excluding_header` | bits | modeled_bits - 32 |
| `compression_ratio` | ratio | modeled_bits / (8n); omitted for n = 0 |
| `header_share` | fraction | 32 / modeled_bits |
| `token_count` | tokens | Tokens emitted |
| `byte_comparisons` | byte comparisons | RLE: one comparison of each byte with the current run byte (= n-1). LZ77: each `data[p+k]==data[p-d+k]` evaluation, including the failing one |
| `comparisons_per_input_byte` | comparisons/byte | byte_comparisons / n |
| `candidate_offsets` (lz77) | offsets | Offsets tried = sum over tokens of min(W,p) |
| `literal_tokens`, `match_tokens`, `matched_bytes`, `mean_match_length`, `final_token_without_next_byte` (lz77) | tokens / bytes | Token structure |
| `maximal_run_count`, `split_runs`, `extra_tokens_from_splitting`, `max_run_length` (rle) | runs / tokens / bytes | Run structure; split_runs = runs longer than 255 |

Both methods' `byte_comparisons` use the same unit: one byte-equality test. LZ77 also
reports `candidate_offsets`, which has no counterpart in RLE.

### Other result files

- `results/checks.csv`: `method` is `rle`, `lz77`, or `input` (checks on the saved input itself).
  Check names: `family_properties` (input matches its family definition and construction metadata),
  `decode_roundtrip` (supplied decoder reproduces every byte), `modeled_bits_recount` (independent
  field-width recount = supplied counter = saved value), `maximal_runs_and_split` (RLE),
  `longest_match_rule` (LZ77, brute-force re-derivation of every token).
- `results/predictions.csv`: `case_id,method,metric,predicted,measured,measured_minus_predicted,basis`.
  `basis` is one of: `exact model ...` (rules of report Section 3 evaluated over the construction
  parameters), `approximate model ...` (CH_SR, assumes no match across runs), `expected value ...`
  (RLE on WR), `estimate ...` (LZ77 literal fraction on WR, (255/256)^64), `upper bound ...`, `exact: n-1`.
  The metric `literal_fraction` (WR only) is literal_tokens / token_count, computed by `predict.py`.
- `results/structure.csv`: `case_id,method,kind,value,count`, where `kind` is `run_length` (RLE,
  maximal runs before splitting), `match_length` or `offset` (LZ77 match tokens only).
- `results/summary_table.csv`: `case_id,family,n,method,token_count,modeled_bits,compression_ratio,
  byte_comparisons,decoder_roundtrip_passed`.

## Figure/table to evidence map

| Report item | Cases | Source file(s) | Command |
|---|---|---|---|
| Table 3 (hand traces, Section 3) | WK_RUN, WK_BLK | `results/traces/WK_*` | `python code/run_all.py` |
| Tables 5-6 (families, case inventory, Section 6) | all 29 | `data/manifest.csv`, `data/generation_settings.json` | `python code/generate.py` |
| Table 8 (core results, Section 7.1) | LR_*, RB_*, WR_* (core) | `results/summary_table.csv` (from `results/measurements.csv` and `results/checks.csv`) | `python code/run_all.py`, `python code/check_all.py` |
| Figure 1 (ratio and work by family) | the same | `results/plots/fig_ratio_by_family.csv`, `fig_work_by_family.csv` | `python code/plots.py` |
| Structure paragraph (Section 7.1) | LR_*, RB_*, WR_*, CH_D64 | `results/structure.csv` (plot: `results/plots/fig_lz77_match_lengths.*`) | `python code/run_all.py` |
| WR estimates and prediction check (Sections 3, 7.1) | all | `results/predictions.csv` | `python code/predict.py` |
| Table 9 (challenge, Section 7.2) | CH_D64, CH_D65, CH_SR, CH_HDR16 | `results/measurements.csv`, `results/predictions.csv` (plot: `results/plots/fig_challenge_ratio.*`) | `python code/run_all.py`, `python code/predict.py` |
| Section 3 block-segment numbers (9, 12, 19, 34 tokens) | single 96-byte segments | derived by the Section 3 rule; reproduced by `code/predict.py: lz77_from_segments([[b, 96]], 96)` | see function |
| Slide 7 chart (`slides/presentation.pdf`) | LR_16384, RB_16384, WR_16384 | `results/plots/fig_slide_main.csv` (the deck draws a native chart from these values) | `python code/plots.py` |
| Slide 9 table | CH_D64, CH_D65, CH_SR, CH_HDR16 | `results/measurements.csv` (same values as Table 9) | `python code/run_all.py` |

The slides follow the course's two-student presentation template (10 slides, 5 minutes).
`slides/presentation.pdf` is PowerPoint's export of the animated deck `slides/presentation.pptx`
(the animations exist only in the .pptx, which is kept outside the ZIP).
Presenters: Student 1 slides 2, 4, 5, 7; Student 2 slides 3, 6, 8, 9; both slides 1 and 10.

## Members, roles, files and functions

| Member | Lead role (brief p.4) | Files / functions |
|---|---|---|
| Student 1 Muhammad Rayyan (26I-7827) | RLE encoder and work counters; traces of maximal runs and count splitting; reconstruction/progress argument; run-dependent size and work predictions | `code/rle.py: encode_rle, _stats`; `code/predict.py: rle_from_segments`; `code/check_all.py: check_rle_rules` |
| Student 2 Hamza Mahmood (25I-7810) | LZ77 encoder and comparison counters; reference traces; progress and search-cost argument; distance/header challenge | `code/lz77.py: encode_lz77, _stats`; `code/predict.py: lz77_from_segments`; `code/check_all.py: check_lz77_rules, best_match_bruteforce` |
| Joint | Input design, runner, checks, plots, packaging, interpretation | `code/generate.py` (Student 1 led `long_runs`), `code/run_all.py`, `code/check_all.py: check_family, write_summary, main`, `code/plots.py`, `code/package.py` |

Planned against actual work: each lead owns and has reviewed their encoder, but both encoders
and the supporting scripts were drafted with AI assistance (Claude via Claude Code) rather than
written from scratch. This mapping matches Appendix A of the report; Appendix B declares the
assistance and each member's personal verification.

Supplied code: `code/codecs_supplied.py` (CS5005 course staff), unchanged. AI assistance is
declared in Appendix B of the report.
