# Security Policy

## Supported versions

Only the current `main` branch is supported for security fixes. This project is pre-release software and has no supported production release yet.

## Reporting a vulnerability

Do not disclose a security issue in a public issue or pull request. Use GitHub's private vulnerability reporting for this repository if it is available, or contact the repository owner privately through GitHub.

Do not include patient data, credentials, internal hostnames, or other sensitive information in a report. Provide a minimal reproduction with synthetic data whenever possible.

## Sensitive data

This project is intended to process hospital report content. Never place real patient data in:

- issues or pull requests
- test fixtures or sample files
- screenshots or attachments
- logs, stack traces, or diagnostic output

Use synthetic or explicitly approved de-identified data for development and testing.
Approved evaluation samples must remain outside the repository and follow the protocol in [`docs/m3-evaluation.md`](docs/m3-evaluation.md).

## Security requirements for changes

Changes must preserve these project constraints:

- no runtime network access or telemetry
- no registry reads or writes by application code
- no writes outside the application folder's `data/` directory
- no hidden downloads or automatic updates
- no unverified runtime assets
- no application-level crash reporting that contains report content
- no background or automatic screen capture; capture starts only from an explicit user action
- no persisted screenshots, OCR results, or history in the desktop preview; user preferences are confined to `data/settings.ini`; clipboard writes happen only from the explicit copy button or the enabled automatic-copy setting

Report any change that conflicts with these requirements before merging it.
