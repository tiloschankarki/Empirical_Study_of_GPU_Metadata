# Reproduction details for the GPU metadata study

This document accompanies revised Appendices A–G. It is intended for repository documentation rather than the paper. It preserves implementation and verification information removed from the appendices, including details found in the appendices embedded in the supplied `main.pdf`.

The source for these records is the supplied manuscript and appendix text. The experiment code, raw data, models, predictions and numerical bundles were not included in the supplied ZIP. Statements about prior checks below describe what those sources report; those checks were not independently rerun during this editorial revision.

## Input identity

The supplied PDF identifies the analyzed execution-summary Parquet input as follows. The current `appendix_A.tex` omitted this fingerprint, but the PDF retained it.

| Input | Reported SHA-256 |
| --- | --- |
| Raw execution-summary Parquet | `acd868090a64c8852ee2586510a0384111aed0378905f5405d2be6779062e963` |
| Primary experiment configuration | `4908e86e7526c8ecc298facd46089ac94fd4dec5094eee47af24987237653e61` |
| Primary canonical Parquet | `10a3a86c977701c3c26f0bdce231aeb294676d71fef772b96309ceab3d21b0a0` |
| Independent primary split map | `222d5c8464ccb48e9a507a81fd838728cee5707e380254340a9c0917426cbaf1` |

These are reported fingerprints of individual experiment inputs, not checksums calculated from the supplied ZIP. They cannot be verified without the corresponding files. The source does not supply a complete mapping from these roles to repository paths. No local filename has been invented.

The raw file contains 40,522,321 records and 14 fields, with 36,685,018 distinct non-null pod IDs and 501,183 distinct non-null workload IDs. Its Parquet metadata does not independently identify the release. Attribution to the 2026 ASI release follows the dataset documentation used by the author. Pod IDs are not unique row keys.

## Dataset construction and checks

The primary filter is the combined predicate:

```sql
workload_id IS NOT NULL
AND job_type_public IN ('training', 'offline_inference', 'online_inference', 'dev')
```

The two conditions are applied together. There is no intermediate filtering file implied by the separately reported non-null-ID count. The original physical type labels are retained without recoding. There is no deduplication, row sampling, execution aggregation, duration trimming or outlier removal.

The canonical data preserve qualifying source rows in source order, their physical row ordinals and split assignments. Row ordinals are alignment keys, not model features. The PDF reports validation of schema, counts, positive finite durations, unique row ordinals, split-map agreement and absence of workload overlap. It reports validation over all 4,709,624 canonical rows, no invalid feature, population or row-locator records and agreement with the independent split map. A lossless comparison against the raw input was not repeated in the fitting environment because that input was unavailable there.

The raw duration quantiles use continuous quantiles at probabilities 0.50, 0.95 and 0.99. They describe the raw source, not the filtered population. Target validation stops on invalid values rather than dropping records.

### Workload assignment

This rule remains in Appendix A because it determines experimental membership:

1. Serialize `[split_seed, workload_id]` as compact UTF-8 JSON with `ensure_ascii=False` and `separators=(',', ':')`.
2. Compute SHA-256.
3. Interpret the first eight digest bytes as an unsigned big-endian integer and divide by `2**64`.
4. Assign values below 0.70 to training, values from 0.70 to below 0.85 to validation and the rest to testing.

The workload ID's original serialization type and any conversion performed before JSON serialization must be checked against the actual implementation. The supplied text does not specify these beyond the rule above. Do not introduce trimming, type conversion or rounding when reconstructing it without checking the code.

For Experiment 3, remove the union of test workload IDs from primary-population splits 20260927 and 20261020 before applying new split seeds. Only membership is used for exclusion, not historical test outcomes. The ten seeds were fixed in advance and could not be replaced after failed runs. All ten completed according to the records.

## Encoding, fitting and saved-model checks

Appendix B retains the feature groups, category mapping procedure, full 12-candidate grid, explicit training settings and available selected-model configurations. Category mappings are built from training rows only. Missing values are removed before converting categories to strings, sorting unique strings and assigning zero-based codes. Missing and unseen categories receive −1. `is_genai_request` is categorical. Numeric predictors use float64 with NaN for missing values. The literal `unknown` model category remains an observed category.

The configuration disables target encoding and lifecycle-derived encoding. Saved encoding dictionaries are described as accompanying selected models, but are not included in the supplied ZIP.

The native LightGBM protocol specifies validation prediction at the retained best iteration and storage of the corresponding model. The supplied sources say that callback configuration, prediction-iteration handling and model serialization have not been independently checked against the executed code. Per-round learning curves are unavailable. Short selected models should not be interpreted as proof of failed training or an incorrectly shortened round budget.

Available selection tables cover 18 primary four-type models, two models for the second Experiment 2 split and 20 restricted-population models: 40 distinct models. The first Experiment 2 pair reuses two of the primary models. These 40 entries do not include selected configurations for the separately fitted two-type comparisons in Appendix C. The sources do not supply those configurations.

The records for the 40 models are described as containing unrounded validation LogMAE, candidate IDs, best iterations and both seeds. In Experiment 2 split 20261020, the reported full-precision validation losses are 0.7852658401015193 for M0 (candidate 2, 141 rounds) and 0.8237959010870514 for M1 (candidate 1, 5 rounds).

## Additional environment and resource records

The experiment-specific software table remains in Appendix B. Versions below are transcribed from the supplied text, not checked against installed packages or release registries.

| Record | Reported value |
| --- | --- |
| Primary fitting RAM | 33,492,422,656 bytes |
| Additional primary dependencies | narwhals 2.26.0; python-dateutil 2.9.0.post0; six 1.17.0; tzdata 2026.5 |
| Primary fitting Python | Native CPython 3.12.10 under a documented portability exception to the historical 3.12.14 environment |
| Canonical-data preparation Python | 3.12.14 |
| Restricted-study registered logical CPUs | 2 |
| Restricted-study registered RAM | 13,605,818,368 bytes |
| Restricted-study sampled process-RSS ceiling | 8 GiB |
| Restricted-study available-memory reserve | 2 GiB |
| Restricted-study resource sampling interval | 0.25 seconds |

The primary run is reported to have passed 54 tests, canonical-data validation and a CPU feasibility check. The restricted registration does not establish the CPU model or a complete dependency lock for each worker. Its environment is a registration record, not proof of each worker's executed environment. The reported results contain 240 candidate outcomes and ten selected pairs.

## Pairing, numerical handling and tolerance

Paired evaluation requires identical ordered physical row ordinals and matching workload IDs, type labels and duration targets. The primary implementation rejects null or duplicate row ordinals and mismatched pairing. It does not silently join away unmatched records.

LogMAE uses raw log predictions. Errors in hours use `expm1(max(log_prediction, 0))`. Nonfinite inverse-transform errors make affected summaries undefined rather than removing rows. No inverse-transform overflow is reported. Spearman correlation uses average ranks of log targets and raw log predictions and is undefined for constant inputs or fewer than two observations.

The specified metric-reproduction tolerance is `1e-12` in both absolute and relative terms. File-integrity checks, metric reproduction from fixed predictions, saved-model inference and complete refitting are different checks. Agreement in one does not establish the others. Deterministic settings do not prove cross-platform numerical identity.

## Frequency-cutoff correction history

The original frequency sorting did not specify a secondary key. The deterministic rule used in the manuscript and revised appendices sorts by descending execution count and then ascending workload ID. The first `ceil(0.01 * W)` workloads form the top 1%.

Recomputation changed top-group membership and its allocation of signed loss differences in six splits: 20261028, 20261029, 20261031, 20261101, 20261104 and 20261106. The sources report that execution shares, aggregate LogMAE differences, contribution signs and win counts under both weightings did not change. Split 20261102 and the main-paper weighting-reversal figure retain their reported values.

Table E.2 contains the recomputed contributions. The corresponding original figure source `figures/F08_concentration_attribution.pdf` was not supplied, so its plotted values cannot be checked against that table during this revision. Retain or regenerate the version using the deterministic rule before compiling the final paper. Do not restore the earlier unspecified tie ordering.

## Reported materials and previous verification

The original G.3 names a local project, `Empirical Study on GPU's metadata`, and gives this repository address:

<https://github.com/tiloschankarki/Empirical_Study_of_GPU_Metadata>

The address is retained as a record, not as a claim that the repository or complete materials are publicly available. The repository and its contents were not accessed during this revision. The original text says that external numerical bundles required for Experiments 1 and 2 are not included in that repository; neither those bundles nor a verified retrieval route was supplied here.

The original text describes retained analysis code, configurations, category mappings, candidate and selected-model records, predictions, environment specifications, integrity inventories and reproduction instructions. No complete inventory with concrete paths was supplied, so one cannot be reconstructed accurately.

The original G.3 reports these previous checks:

- Experiment 1: saved-prediction metrics and bootstrap intervals.
- Experiment 2: validation inference using saved models.
- Experiment 3: deterministic attribution using ten original workload-loss tables.

These are source-reported checks, not results newly verified in this revision. Complete independent retraining remains unverified. Prediction-time feature availability and scheduler outcomes remain unverified.

## Material still needed for complete reproduction

- Corresponding raw/canonical data and split maps to check the reported fingerprints and workload serialization.
- Experiment source, exact configurations, model files, category dictionaries and unrounded numerical outputs.
- Two-type population train/validation counts, workload counts and selected-model configurations.
- Exact bootstrap implementation, including random-generator choice, workload ordering and percentile implementation where exact numerical reproduction is required. Seeds and resampling procedures remain in Appendices D and F.
- External bundle locations and a checked repository revision or release containing the intended reproduction instructions.
- Original figure PDFs, main LaTeX source, bibliography, class files and other build dependencies.

These gaps are not filled by assuming that unavailable files exist or inventing implementation details.
