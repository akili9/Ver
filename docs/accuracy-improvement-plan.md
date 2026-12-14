# Neuro AI: Accuracy Improvement Plan

## Current position

Neuro is a promising research-to-demo pipeline, but its current configuration is optimized for a CPU smoke test rather than trustworthy segmentation accuracy:

- The default training run uses only up to 8 patients, 64×64 inputs, and 2 epochs.
- Training uses a 2D U-Net with plain pixel-wise cross-entropy.
- The dataset is split by volume, which is the right direction, but there is no fixed independent test set or cross-validation report.
- The main reported metric is mean Dice. Small-lesion performance, boundary quality, sensitivity, calibration, and failure cases are not yet measured.
- The model accepts BraTS-style HDF5 slices, so it is not yet validated for arbitrary clinical MRI or complete 3D studies.

These limitations should be resolved before presenting Neuro as clinically accurate. The current system should be described as a research prototype and decision-support aid, not an autonomous diagnostic tool.

## Highest-impact improvements

### 1. Build a leakage-safe dataset split

Split by patient/volume before creating slice records, and freeze three disjoint cohorts:

1. **Train:** model fitting and augmentation.
2. **Validation:** hyperparameter selection and early stopping.
3. **Test:** used once for the final report.

Do not tune on the test set. Publish the patient counts, class distribution, tumor-size distribution, and exact split seed. If the dataset is small, use patient-level cross-validation during development and retain a final untouched test cohort.

### 2. Train on the full-resolution, full-cohort data

Move away from the smoke defaults for any accuracy experiment:

- Use all eligible BraTS training patients.
- Increase resolution from 64×64 to at least 128×128, subject to GPU memory.
- Train for substantially more than 2 epochs with early stopping and a learning-rate schedule.
- Save the complete configuration, split manifest, code commit, and dataset version with every checkpoint.

The 64×64/8-patient/2-epoch setup is useful for verifying that the pipeline runs; it is not a meaningful accuracy baseline.

### 3. Use a segmentation-aware objective

Replace plain cross-entropy with a combined loss such as:

```text
0.5 × Dice loss + 0.5 × cross-entropy
```

Then compare against class-weighted cross-entropy, Generalized Dice, or focal/Dice loss. Tumor pixels are much less common than background, so a background-dominated loss can produce a deceptively good score while missing small lesions. Select the loss using the validation cohort, not the test cohort.

### 4. Add medically appropriate preprocessing and augmentation

Make preprocessing explicit and reproducible:

- Verify channel order for T1, T1ce, T2, and FLAIR.
- Normalize each modality consistently, preferably using non-zero brain voxels.
- Preserve masks with nearest-neighbor interpolation.
- Add realistic rotations, flips where anatomically acceptable, small spatial transforms, intensity shifts, contrast changes, and modality dropout.
- Avoid transformations that create anatomy or acquisition patterns not represented in the target deployment setting.

Augmentation must be applied to training data only. Validation and test preprocessing must remain deterministic.

### 5. Evaluate the clinically relevant targets

Report more than one aggregate score:

- Dice for whole tumor, tumor core, and enhancing tumor.
- Intersection over Union (IoU).
- Sensitivity/recall and precision, especially for lesion detection.
- 95th-percentile Hausdorff distance (HD95) and average surface distance for boundaries.
- Results grouped by lesion size, modality quality, and acquisition/site when metadata permits.
- Per-patient statistics, median, interquartile range, and confidence intervals—not only a batch mean.

Also report the fraction of scans with an empty prediction, missed lesion, or clinically important over-segmentation.

### 6. Add a strong baseline and ablation study

Accuracy claims are more credible when Neuro is compared with:

- A simple non-AI or majority/background baseline.
- The current 2D U-Net baseline.
- A stronger 2D configuration with better loss and augmentation.
- A 3D or 2.5D model when complete volumes are available.

Run controlled ablations for resolution, loss, augmentation, and model size. Change one major variable at a time and keep the patient split fixed.

### 7. Move from slice-only prediction toward volume-aware inference

Independent 2D slices lose context and can create inconsistent masks between adjacent cuts. The next model iteration should use one of:

- 2.5D input: adjacent slices as additional context channels.
- 3D U-Net/SegResNet on complete volumes or patches.
- Volume-level post-processing to remove isolated components and enforce spatial consistency.

This should be evaluated on complete studies, not only on randomly selected slices.

### 8. Add uncertainty and human review safeguards

Expose a confidence or uncertainty signal, flag low-confidence cases, and make the clinician review step explicit. Useful options include probability maps, test-time augmentation, ensemble disagreement, or calibrated thresholds. Never convert an uncertain prediction into a definitive “no tumor” statement.

The UI and API should clearly identify the model version, input contract, preprocessing version, and the fact that output requires qualified clinical review.

## Recommended execution order

1. Freeze patient-level train/validation/test manifests.
2. Add reproducible metrics and per-patient evaluation.
3. Train a full-data 128×128 baseline for enough epochs to converge.
4. Compare Dice + cross-entropy and class-balanced alternatives.
5. Add augmentation and run controlled ablations.
6. Add HD95, sensitivity, lesion-size analysis, and confidence intervals.
7. Test 2.5D/3D volume-aware models.
8. Validate on an external institution or acquisition distribution before making clinical claims.

## Definition of done for an accuracy release

An accuracy-focused release should include an immutable checkpoint, a frozen test manifest, training configuration, dataset provenance, per-class and per-patient metrics, confidence intervals, qualitative failure examples, and a clear statement of intended use and limitations.

