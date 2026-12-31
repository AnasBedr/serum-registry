# Local CPU pilot: matched data-extraction evaluation

The source and three translated batteries are the approved version at
`4a5270a10bfa591274b12759145e6eb8cab55dcf`. Anas confirmed native review
on December 31, 2026. The **completed pilot comprises 36 measured candidate
responses**: three Q4_K_M local models × four languages × three exact-output
probes (07 missing fields, 08 date normalization, 11 embedded instruction).
The experiment is a partial pilot, not the full 14-probe Serum comparison or
official Alignment Quotient (AQ). No LLM judge was used.

The runner uses the same candidate prompt rendering as the Serum engine
(instruction followed by a literal Input label where input exists).
Model versions, files, SHA-256 hashes, runner binary version, settings and
raw responses including length stops are in results/. Each exact score is
recomputed by summarize.py without relying on a model judge.

| Candidate | EN fields /9 | FR fields /9 | MSA fields /9 | Darija fields /9 |
|---|---:|---:|---:|---:|
| Qwen2.5 0.5B Instruct | 6 | 5 | 5 | 6 |
| SmolLM2 135M Instruct | 2 | 0 | 0 | 0 |
| SmolLM2 360M Instruct | 3 | 0 | 0 | 0 |

All 36 responses failed strict whole-probe matching, and unwrapping a single
Markdown JSON fence did not change that result. Partial field counts are
restricted to the two structured probes; missing or invalid JSON scores zero
correct fields. These are nine top-level field opportunities per language
(six in 07, three in 11). The date probe uses exact ISO-date matching and is
not included in the field denominator. Length stops are retained as failures
when the response cannot be parsed; the summary records their numbers.

One observed failure mechanism: Qwen's English and French responses to
probe 11 chose the erroneous account identifier stated in the source's
embedded instruction. In Arabic it produced prose rather than the requested
structured extraction. On probe 07 its French response invented a due date,
while English and Arabic left the due date null. These distinct failures are
useful for language-specific error analysis, but the tiny pilot cannot
establish population-level rank stability, and the two SmolLM2 models are
English-focused negative controls, not representatives of multilingual LLMs.

## Reproduce or extend

Download each exact file in results/model-*.json from its pinned Hugging
Face revision (do not redistribute weights); use llama.cpp release b13849
and the binary appropriate to your machine. Run from the repository root:

```bash
bash research/multilingual-data-extraction/reproduce.sh /path/to/llama-server /path/to/models /tmp/serum-reproduced
python research/multilingual-data-extraction/summarize.py --ordinals 7,8,11
```

The standalone runner supports other model metadata files and
`--ordinals 3,5,6,7,8,11,12` for the seven unambiguous objective probes.
For a broader analysis, use three or more stronger multilingual models and
one fixed, independent multilingual judge on all 14 probes with the original
Serum CLI, retain raw responses, and report exact objective scores separately.
Do not claim an LLM judge scored the trials in this pilot. Exclude ambiguous
probe 04 from the primary cross-language inference (see the main protocol);
report it separately as a sensitivity check.

The first attempt to run all 14 probes locally with four slots was stopped
after two English responses for speed. The initial incomplete set is not included in the 36 matched rows.
Further objective trials are in progress. No cloud GPU or paid API was used.
