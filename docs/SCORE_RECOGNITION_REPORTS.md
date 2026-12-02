# Score recognition reports

The report button is available in the create and edit forms only after a successful score-image recognition. Submitting the form is an explicit choice to save a local report; opening or canceling it does not save anything.

## What is saved

By default, each report is written under `var/score-recognition-reports/<report-id>/`:

```text
<report-id>/
  score-image.jpg       # .png or .webp when appropriate
  model_output.json     # sanitized raw model responses and combined detections
  report.json           # schema, generated ABC, current corrected content, comment
```

`report.json` uses schema `notara.score-recognition-report`, version `1.0`. It records the inference request ID, submission time, image MIME type and SHA-256 digest, generated ABC, current score content and format, and the optional user comment. It intentionally excludes account names and IDs. Model output is sanitized for secret-like keys, embedded image data, unsupported values, and excessively long strings.

Every package is marked `pending_manual_review` with `training_eligible: false`. The user's current ABC/text is feedback, not verified ground truth. Reports must be reviewed and curated before any future training use. This feature does not train a model, upload a dataset, or make another Roboflow/third-party request. There is no web endpoint to list or download saved reports.

## Storage and limits

Set `SCORE_RECOGNITION_REPORTS_DIR` to an absolute path or a path relative to the repository root. The default directory is excluded from Git except for its empty `.gitkeep`. The backend creates a report subdirectory only after submission, using a generated ID and an atomic directory rename. Keep the directory private and configure persistent, access-controlled storage before relying on reports in a deployed environment. No retention or automatic deletion policy is configured.

The endpoint requires an authenticated session and CSRF token. It accepts the existing JPG/PNG/WebP image limits (4 MiB and 40 million pixels), at most 2 MiB of model JSON, and at most 1,000 characters for each score content and comment. Model inference results remain in browser memory until a report is explicitly submitted or the page is left.
