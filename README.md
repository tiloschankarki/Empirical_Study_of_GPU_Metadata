# Evaluating the Predictive Value of Workload-Type Metadata in GPU Clusters

### Baseline Dependence, Partition Sensitivity, and Evaluation Weighting

**Tiloschan Karki | Independent Research | 2026**

This research examines whether workload-type metadata provides additional predictive value for execution-duration prediction in GPU clusters.

My initial interest was in understanding whether information about the objective of a workload could help improve resource prediction in GPU clusters. While exploring existing research and publicly available traces, I became interested in measuring how much predictive value could be obtained from workload-type metadata alone.

Using the Alibaba ASI GPU trace, I conducted a series of experiments to understand how this predictive value changes depending on the information available to the baseline predictor, the composition of workload partitions and how prediction errors are evaluated.

## Manuscript

- [Research manuscript (PDF)](manuscript/main.pdf)
- [LaTeX source and supplementary materials](manuscript/README.md)

## Dataset

The Alibaba ASI GPU trace contains approximately 40.5 million execution records. After applying the eligibility criteria, the primary population used in this study consists of 4,709,624 executions belonging to 473,265 distinct workloads.

The study considers four workload types: training, offline inference, online inference and development.

For Experiment 3, workloads belonging to the test partitions of the earlier experiments were excluded, leaving a population of 3,372,430 executions across 341,617 workloads.

The dataset preparation and eligibility criteria are described in the [preprocessing documentation](docs/preprocessing.md).

## Experimental Methodology

LightGBM regression models are used to predict execution durations on a logarithmic scale. The data is partitioned at the workload level to ensure that executions belonging to the same workload do not appear across training, validation and test partitions within a split.

The experiments use a shared hyperparameter grid, with model selection performed separately for each feature configuration using validation error.

Prediction errors are evaluated using execution-weighted LogMAE, equal-workload LogMAE and, for the primary held-out evaluation, mean absolute error in hours. Paired workload-level bootstrapping is used to estimate uncertainty in the held-out results.

## Experiments and Results

### Experiment 1: Baseline Dependence

The first experiment examines how much workload-type metadata improves prediction as more information is made available to the baseline model.

Three baseline configurations are evaluated on a fixed held-out test partition across three model-fitting seeds.

| Baseline configuration | Mean relative LogMAE improvement |
| --- | ---: |
| Resource features | 10.95% |
| Resource and priority features | 5.88% |
| Resource, priority and application/model features | 1.05% |

The improvement obtained from adding workload-type metadata decreases considerably as the baseline becomes more informative.

Under the richest baseline, the 95% bootstrap confidence intervals include zero for all three fitting seeds. Mean absolute error in hours also increases despite the reduction in LogMAE.

Further analysis across duration groups shows that the improvements are not consistent across short- and long-duration executions.

[Experiment 1 — Source code, results and analysis](experiments/experiment-1/README.md)

### Experiment 2: Partition Sensitivity

The findings from the first experiment motivated an investigation into whether the observed improvements were sensitive to the composition of workload partitions.

Two workload-disjoint partitions are compared while keeping the model-fitting seed fixed.

| Split seed | Relative validation LogMAE improvement |
| --- | ---: |
| 20260927 | +2.08% |
| 20261020 | −4.91% |

Adding workload-type metadata improves prediction in one partition but increases prediction error in the other.

To better understand this difference, the analysis examines how executions are distributed across workloads and how frequently executed workloads contribute to the overall difference in prediction errors.

[Experiment 2 — Source code, results and analysis](experiments/experiment-2/README.md)

### Experiment 3: Evaluation Weighting

The third experiment extends the partition sensitivity analysis to ten predefined workload-disjoint partitions of a restricted population.

In addition to execution-weighted LogMAE, prediction errors are evaluated by assigning equal weight to each workload.

| Evaluation metric | Improved partitions | Mean relative improvement |
| --- | ---: | ---: |
| Execution-weighted LogMAE | 8/10 | 0.63% |
| Equal-workload LogMAE | 9/10 | 2.53% |

In one of the partitions, adding workload-type metadata increases execution-weighted LogMAE by 2.02% while reducing equal-workload LogMAE by 0.98%.

This changes the ranking of the two models without retraining either model or changing their predictions.

The results from Experiments 2 and 3 are based on validation data and are treated as exploratory findings rather than independent test results.

[Experiment 3 — Source code, results and analysis](experiments/experiment-3/README.md)

## Main Findings

The results suggest that the predictive value of workload-type metadata depends on the information already available to the baseline predictor. The measured improvement is also sensitive to the composition of workload partitions and the way prediction errors are aggregated.

These findings highlight the importance of considering baseline configurations, workload distributions and evaluation metrics when assessing the predictive value of additional metadata in GPU cluster traces.

## Repository Structure

```text
manuscript/                 Research manuscript and LaTeX source
experiments/
    experiment-1/           Baseline dependence
    experiment-2/           Partition sensitivity
    experiment-3/           Evaluation weighting
figures/                    Research figures
analysis/                   Analysis and verification scripts
docs/                       Methods and supporting documentation
```

Each experiment directory contains its corresponding implementation, experimental results and documentation.

## Reproducing the Experiments

The following documentation provides information on dataset preparation, experimental settings and reproduction of the reported results:

- [Preprocessing methods](docs/preprocessing.md)
- [Experimental implementations](experiments/README.md)
- [Reproduction guide](docs/reproduction.md)
- [Figures](figures/README.md)
- [Supporting numerical results](docs/evidence-guide.md)

The numerical consistency of the saved experimental records can be checked without retraining the models by running:

```bash
python3 -B analysis/verify_repository.py
```

Reproducing the experiments from the original dataset requires access to the Alibaba ASI trace, the external experimental artifacts and the corresponding software environments. These requirements and the remaining reproduction limitations are described in the [reproduction guide](docs/reproduction.md) and [source gaps](docs/source-gaps.md).

## Limitations

The study uses a single GPU cluster trace and a selected population of workloads. Although workload-disjoint partitions are used throughout the experiments, the results do not establish generalization across different time periods or GPU clusters.

The validation partitions used in the later experiments can contain overlapping workloads, which limits their interpretation as independent experimental replications.

The scope of this study is execution-duration prediction. The experiments do not evaluate the impact of these predictions on GPU scheduling, resource utilization or other operational metrics.

## Research Status

Completed independent research study. Manuscript prepared for preprint submission.

## License

See [LICENSE](LICENSE). The original dataset and third-party materials remain subject to their respective terms.