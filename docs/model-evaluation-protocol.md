# Neuro AI: Model Evaluation Protocol

This protocol defines how Neuro should measure segmentation quality before an accuracy claim is made.

## Intended use of the result

Evaluation is for research and decision-support development. It does not establish clinical safety, regulatory clearance, or suitability for independent diagnosis. Every prediction must remain subject to qualified human review.

## Dataset and split requirements

Use BraTS-compatible data with documented provenance, modality order, label mapping, preprocessing, and inclusion/exclusion rules.

Create the split at the patient/volume level:

| Split | Purpose | May influence model or thresholds? |
|---|---|---|
| Train | Fit weights | Yes |
| Validation | Select architecture, loss, threshold, and stopping point | Yes |
| Test | Final unbiased estimate | No, until the protocol is locked |
| External test | Check generalization to another site/acquisition | No |

No slices from one patient may appear in more than one split. Record the split manifest and its hash so that future runs can be reproduced.

## Required preprocessing checks

For every split, verify:

- Four channels are present and mapped to the intended MRI sequences.
- Image and mask dimensions match.
- Label values are valid and mapped consistently from BraTS `{0, 1, 2, 4}` to model classes.
- Image normalization is deterministic and does not use statistics from the test set.
- Masks use nearest-neighbor resizing only.
- No patient identifiers or duplicate slices cross the split boundary.

Before inference, reject malformed files and log the exact model and preprocessing version used.

## Primary metrics

Calculate metrics per patient, then summarize across patients. Do not treat every slice as an independent patient-level observation.

### Region overlap

- Dice similarity coefficient for whole tumor, tumor core, and enhancing tumor.
- IoU for the same regions.

For a region with prediction `P` and ground truth `G`:

```text
Dice = 2|P ∩ G| / (|P| + |G|)
IoU  = |P ∩ G| / |P ∪ G|
```

Define the empty-mask convention in advance. For example, an empty prediction and empty reference may count as a correct negative for detection reporting, while overlap metrics should be reported separately so clear slices do not hide lesion failures.

### Detection and boundary quality

- Sensitivity/recall: how often a real lesion is detected.
- Precision: how often predicted lesion pixels are supported by the label.
- HD95: robust boundary distance, excluding the most extreme 5% of distances.
- Average surface distance where surface quality matters.

Report the number of false-negative patients and false-positive patients explicitly.

## Required subgroup analysis

Break results down by:

- Whole tumor, tumor core, and enhancing tumor.
- Small, medium, and large lesions.
- Clear/negative slices versus lesion-containing slices.
- Modality or acquisition subgroup when metadata is available.
- Internal test versus external test data.

Include sample counts for every subgroup. Do not report a subgroup metric with no denominator.

## Statistical reporting

For every primary metric, report:

- Number of patients and number of studies.
- Mean and median.
- Standard deviation or interquartile range.
- 95% confidence interval, preferably obtained by patient-level bootstrap.
- The exact checkpoint, code commit, configuration, and split manifest.

When comparing two models, use paired patient-level differences because both models should be evaluated on the same test patients. Avoid claiming an improvement from a difference smaller than the uncertainty interval without an appropriate statistical test.

## Threshold and calibration policy

If probabilities are thresholded or post-processed, select thresholds and connected-component rules on validation data only. Lock them before evaluating the test set.

If the product displays confidence, validate calibration with reliability curves or expected calibration error. A high softmax score must not be presented as clinical certainty unless it has been calibrated and tested for the intended population.

## Qualitative review

For each release, retain representative examples of:

- Correct large-lesion segmentation.
- Small-lesion detection.
- Missed lesion or false-negative case.
- Excessive over-segmentation.
- Boundary failure.
- Poor-quality or out-of-distribution input.

Review overlays at the full available resolution. A small thumbnail or a favorable demo case is not sufficient evidence of accuracy.

## Out-of-distribution and failure handling

Test behavior on missing modalities, altered intensity, unexpected dimensions, corrupted HDF5 files, and non-BraTS inputs. The system should fail safely, reject unsupported inputs, or flag them for review rather than silently producing a confident result.

Track:

- Input rejection rate.
- Inference failure rate.
- Empty prediction rate.
- Low-confidence and manual-review rate.
- Latency and resource usage.

## Release gate

Do not label a checkpoint “accurate,” “clinical,” or “production-ready” unless the release has:

1. Patient-level held-out test results.
2. Per-class Dice, sensitivity, precision, and boundary metrics.
3. Subgroup and failure-case analysis.
4. Confidence intervals and reproducible artifacts.
5. External validation or an explicit statement that external validation is pending.
6. Human-review, intended-use, and limitation language in the UI and API documentation.

