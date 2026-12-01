# Reproduce the recovered numerical results

Run these commands from the repository root with Python 3.12 or newer. Use a fresh temporary directory for generated files. The [recovered inventory](recovered-artifacts.tsv) records 227 audit entries with source-relative identifiers, archive member paths, sizes, SHA-256 values and Parquet row counts. The [outer bundle checksums](external-bundles.SHA256SUMS) bind the original Experiment 1 ZIP and the two local evidence bundles. These are local files and this change provides no public download endpoint.

```sh
python3 -B analysis/verify_repository.py
scratch=$(mktemp -d)
```

## Experiment 1 · Held-out evaluations

The original content-addressed ZIP is at `~/Downloads/ASI_COMPLETED_2026-10-13.zip` on the audit machine. Compare its SHA-256 against the outer manifest before extraction. Always extract the ZIP fresh. The existing Downloads extraction contains two additional files and fails the archive's exact inventory check.

```sh
shasum -a 256 "$HOME/Downloads/ASI_COMPLETED_2026-10-13.zip"
unzip -q "$HOME/Downloads/ASI_COMPLETED_2026-10-13.zip" -d "$scratch/e1"
archive="$scratch/e1/ASI_COMPLETED_2026-10-13"
runner=experiments/experiment-1/reproduction/reproduce_archive.py
python3 -B "$runner" verify --package "$archive" --workspace "$scratch/e1-materialized"
python3 -B "$runner" reproduce --package "$archive" --workspace "$scratch/e1-materialized"
```

The repository runner extends portability by omitting the frozen Windows environment gate. It imports the archived metric implementation, verifies 524 sealed units and assignment provenance, and recomputes 18 evaluations and 1,000 paired workload-bootstrap draws per evaluation at absolute and relative tolerance of 1e-12. Use [the numerical dependencies](reproduction-requirements.txt) for the macOS checks. The archive also retains the original Windows runner and its pins. The saved-model inference outputs and workload-loss derivatives in `~/Downloads/ASI_Reproducibility_Preserved` are catalogued separately. The original archive supplies the inputs needed by this rerun.

## Experiment 2 · Validation partitions

Point `bundle_dir` to the directory holding `experiment-2-validation.zip`. The bundle contains the original validation partitions, paired predictions, fitted models and encodings. The 20260927 models came from the Experiment 1 archive. The 20261020 models came from `asi_robustness_colab_selection.zip` and were verified against its freeze. The October 20 validation parquet came from `~/Downloads/asi_robustness_20261020/selection_inputs`. The September 27 validation parquet came from the `ASI_recovery_20260927` recovery. Both cached prediction sets came from the original instability mitigation work. Its retained reports are under [Experiment 2 diagnostics](../experiments/experiment-2/diagnostics/mitigation/).

```sh
shasum -a 256 "$bundle_dir/experiment-2-validation.zip"
unzip -q "$bundle_dir/experiment-2-validation.zip" -d "$scratch/e2"
python3 -B experiments/experiment-2/reproduction/reproduce_validation.py "$scratch/e2"
```

The script verifies each bundle member, recomputes the saved-model predictions within 1e-12 absolute tolerance and joins 100,221 shared executions. Expect 658,761 and 752,865 validation rows and execution-weighted gains of +2.084% and −4.907%, respectively. Training splits are catalogued in the inventory and stay external.

## Experiment 3 · Deterministic attribution

The [reproduction directory](../experiments/experiment-3/reproduction/) contains the ten original loss tables and their COMMIT and result records, corrected CSVs and figures, a corrected notebook, and the rerun script. The duplicate transport ZIP is optional. The historical results remain at their established paths. The script ranks workloads by execution count descending, then workload ID ascending. This changes the attribution for six splits and preserves the 8/10 execution-weighted and 9/10 equal-workload win counts.

```sh
e3=experiments/experiment-3/reproduction
(cd "$e3" && shasum -a 256 -c inputs.SHA256SUMS)
python3 -B "$e3/correct_exp3_attribution.py" --seeds-dir "$e3/inputs" --output-dir "$scratch/e3"
cmp "$e3/corrected_attribution.csv" "$scratch/e3/corrected_attribution.csv"
cmp "$e3/selected_top_workloads.csv" "$scratch/e3/selected_top_workloads.csv"
```

The byte comparison was verified with Python 3.13.3, NumPy 2.5.4, pandas 3.1.1, PyArrow 26.0.1 and Matplotlib 3.11.2. Use the standalone script for attribution. The corrected notebook still contains historical fitting cells before the analysis appendix.

## Training and artifact gaps

The checks cover Experiment 1 saved predictions and bootstraps, Experiment 2 saved-model inference and shared-execution metrics, and Experiment 3 attribution from saved losses. Full Experiment 1 training, Experiment 2 training including the original 20260927 fitting workflow, and the ten-split Experiment 3 Colab sweep were outside these reruns. Experiment 3's eligible population and historical maps were checked in the earlier local audit and remain external, along with the training bundle. The identities selected by the historical frequency-only tie ordering remain unverified. The original data and model assets listed in the inventory remain at their local sources.

To refresh the repository inventory after intentional edits, run `python3 -B analysis/refresh_repository_manifest.py`, review the diff, and rerun the verifier. It hashes the current working tree, including untracked files that Git does not ignore.
