# MODELS

Every model or dataset used, with license, URL and version. Only public, openly licensed items.

| Name | Kind | Kaggle handle | License | Used for |
| --- | --- | --- | --- | --- |
| Generalist Gaming Agent competition data | dataset | competition `generalist-gaming-agent` | competition rules | harness, sample games, kit |
| Qwen3-VL-4B-Instruct | VLM | `qwen-lm/qwen-3-vl/Transformers/4b-instruct/1` | Apache 2.0 | Phase 0 latency test |
| Qwen3-VL-8B-Instruct | VLM | `qwen-lm/qwen-3-vl/Transformers/8b-instruct/1` | Apache 2.0 | Phase 0 latency test |
| Gemma 4 E4B it | VLM | `google/gemma-4/Transformers/gemma-4-e4b-it/1` | Apache 2.0 | Phase 0 latency test |
| Gemma 4 12B it QAT w4a16 | VLM | `google/gemma-4/Other/gemma-4-12b-it-qat-w4a16-ct/2` | Apache 2.0 | Phase 0 latency test |
| Gemma 4 26B-A4B it | VLM (MoE) | `google/gemma-4/Transformers/gemma-4-26b-a4b-it/1` | Apache 2.0 | Phase 0 latency test |
| Gemma 4 31B it QAT w4a16 | VLM | `google/gemma-4/Other/gemma-4-31b-it-qat-w4a16-ct/2` | Apache 2.0 | Phase 0 latency test (organizer starter's model) |
| Qwen3-VL 2B Instruct | VLM | `Qwen/Qwen3-VL-2B-Instruct` (Hugging Face) | Apache 2.0 | Local CPU tests of the planner prompt and parser only |

Test-only (dev container, random weights, never shipped): `trl-internal-testing/tiny-Qwen3VLForConditionalGeneration`,
`tiny-random/gemma-4-dense` from Hugging Face.
| Qwen3-VL-30B-A3B-Instruct | VLM (MoE, 3B active) | `qwen-lm/qwen-3-vl/Transformers/30b-a3b-instruct/1` | Apache 2.0 | Planner candidate, sample-game eval 2026-12-12 |

| Qwen3.8-Flash-Next W4A16 AutoRound (Intel), Kaggle reshard dfranzen/intel-qwen3.8-flash-next-w4a16-autoround | Qwen Community License 1.0 (custom, public weights; user approved its use on 2026-12-14) | Actor and coach in kaggle/qwen_general |
| Qwen3.8-Flash-Next MTP drafter, dfranzen/albucino-qwen3-8-flash-next-drafter | Qwen Community License 1.0 | Speculative decoding |
| Pennyroyal SGLang v2.5.3 wheelhouse, dataset dfranzen/pennyroyal-v253 | Open source (SGLang Apache 2.0) | Model server |
| Code: ozertuu/gga-agent-0-429 and the notebooks it credits | Apache 2.0 (Kaggle public notebooks) | Base of kaggle/qwen_general, practice-game solvers removed |
| Portable CPython 3.12, dataset carsonrodrigues/py312-portable | CPython (PSF licence) | Interpreter for the SGLang server in kaggle/qwen_general_b |
| Code: goodpjw2008/gga-digit-key-fix-lb-noise-study-lb-0-388 and the notebooks it credits | Apache 2.0 | Base of kaggle/qwen_general_b, practice-game solvers removed |
| goodpjw2008, lightningv08, kalidenaiarys, dennis6886, piloli public GGA notebooks | code | Apache 2.0 | general agents for the five variants (kaggle/variants) |
| Tong Hui Kang, GGA Public Solver (huikang/gga-public-solver, as bundled in the public notebooks) | code | Apache 2.0 | scripted solvers for the 4 released games in cm-full-s |
