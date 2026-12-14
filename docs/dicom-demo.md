# Research DICOM demo

Neuro accepts a single DICOM MR image through the same `/predict` endpoint used
for BraTS HDF5 uploads.

## Implemented changes

The current implementation added:

- `pydicom>=3.0` to the Python dependencies and refreshed `uv.lock`;
- `.dcm` and `.dicom` validation in `POST /predict`;
- DICOM pixel decoding, rescale slope/intercept handling, normalization, and
  resizing in `SegmentationService`;
- safe padding of missing DICOM channels for the existing four-channel model;
- DICOM source format and selected metadata in the API response;
- highlighted-area percentage and review-status cards in the frontend;
- a downloadable plain-text review summary;
- clinician-safe wording that describes results as AI estimates requiring review;
- named CSS transitions, press feedback, hover gating, and reduced-motion
  handling for the changed frontend interactions.

## Supported upload

- File extensions: `.dcm` and `.dicom`
- One image per upload
- DICOM files must contain pixel data
- The current model accepts one image channel and pads the three missing BraTS
  channels with zeros

The frontend also accepts `.h5` and `.hdf5` BraTS slices. Existing HDF5 behavior
is unchanged.

## What happens during inference

1. FastAPI saves the upload to a temporary file.
2. `pydicom` reads the pixel data and basic metadata.
3. Rescale slope and intercept are applied when present.
4. The image is normalized and resized to the model input size.
5. The 2D segmentation model generates a predicted mask and overlay.
6. The API returns the overlay, class-pixel counts, source format, and selected
   metadata such as modality and series description.

Example request:

```bash
curl -X POST http://localhost:8000/predict \
  -F "file=@research-slice.dcm"
```

## Important limitations

This is a research/demo adapter, not a complete clinical DICOM workflow. It does
not yet:

- accept a folder or ZIP containing a full DICOM series;
- identify and register T1, T1ce, T2, and FLAIR sequences;
- reconstruct a complete 3D study;
- calculate a physical tumor volume in mm³;
- preserve or export a segmentation as a DICOM SEG object; or
- establish clinical accuracy for arbitrary hospital MRI data.

The displayed percentage is the proportion of pixels marked on the displayed
2D image. It is not a tumor volume and must not be interpreted as a diagnosis.
All predictions require qualified clinician review.

## Tests carried out

The following checks passed after the implementation:

1. `pnpm run build` — TypeScript compilation and Vite production build.
2. `python -m compileall -q api src` — Python syntax/bytecode compilation.
3. DICOM preprocessing smoke test — generated a valid MR DICOM image, decoded
   it through `preprocess_dicom`, and verified the `(4, 64, 64)` model tensor,
   `(64, 64, 3)` display image, and extracted metadata.
4. `git diff --check` — no whitespace errors in the patch.

The smoke test verifies the adapter and preprocessing path. It does not prove
clinical accuracy or validate a complete hospital DICOM series.

## Next implementation step

For full DICOM-series support, add ZIP or directory upload, group instances by
`SeriesInstanceUID`, sort slices using `ImagePositionPatient`, map the four MRI
sequences, and run inference across the complete volume. That should be paired
with patient-level validation before making clinical performance claims.
