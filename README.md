# AURA — Evidence-Guided AI-Assisted Web Interface Auditing

AURA is a hybrid runtime assurance system for auditing web interfaces. It combines browser-collected evidence, deterministic accessibility and runtime checks, AI-generated candidate observations, and an independent verification stage to identify actionable UI, UX, accessibility, responsiveness, and runtime issues.

> **AI proposes. Evidence supports. Verification decides.**

AURA does not treat an AI model's opinion as a confirmed defect. AI-generated observations are treated as hypotheses and checked against the evidence collected from the page before they become findings.

## What AURA does

AURA is designed for developers, QA engineers, UI/UX practitioners, and accessibility reviewers who need evidence-backed feedback about a running web application.

The primary product is a **Chrome and Microsoft Edge browser extension**. It scans the page the user explicitly activates, then presents findings in a side panel.

AURA can examine:

- **Accessibility:** issues detected by axe-core, including WCAG-related rule violations.
- **UI and UX:** candidate observations about layout, hierarchy, content density, and interaction clarity, subject to evidence-based verification.
- **Responsiveness:** measured layout conditions such as overflow and clipping in the collected viewport.
- **Runtime:** classified browser console errors and failed resource loads observed during the scan.
- **Interaction:** outcomes from the supported safe interaction checks.

AURA complements deterministic tools such as axe-core. It is not a replacement for a full accessibility audit, usability study, or manual expert review.

## How the analysis works

AURA uses one analysis pipeline, shared by the browser extension and the supporting Playwright-based evaluation workflow.

1. **Evidence collection** — The browser collects page structure, element geometry, computed styles, accessibility results, runtime telemetry, and viewport information.
2. **Deterministic analysis** — Directly measurable conditions, including axe-core violations and runtime evidence, are identified without relying on an AI opinion.
3. **AI candidate generation** — When enabled, a selected model can propose additional UI/UX observations from a focused evidence summary and, for image-capable models, a viewport screenshot.
4. **Independent verification** — Candidate claims are checked against the collected evidence. The verifier evaluates target matching and whether measurements support the claimed condition.
5. **Materiality filtering and correlation** — Weak, duplicate, unsupported, or non-actionable claims are rejected or downgraded. Related evidence is correlated into canonical findings.
6. **Finding presentation** — The extension displays final findings with severity, category, verification status, evidence, and recommendations.

An AI confidence score is not treated as proof. Depending on the evidence, a candidate can be confirmed, marked likely, left uncertain, or rejected as not a defect. Design preferences that cannot be established from measurements should not be presented as objective defects.

## Product and components

### Browser extension

The extension is the primary user-facing product. It uses the browser side panel and scans the currently activated tab after the user clicks the AURA toolbar icon.

The extension is built with Manifest V3 and plain JavaScript ES modules. It does not require a frontend build step.

### AURA API and verification service

The API receives a bounded evidence bundle from the extension, runs the verification and finding-aggregation stages, and returns the resulting findings. The extension makes the selected AI-provider request from the browser; the AURA service does not need the user's provider API key for this extension workflow.

### Supporting dashboard and Test Lab

The Streamlit dashboard and Test Lab are supporting development and evaluation infrastructure. The Test Lab contains five benchmark suites with seeded defects and a separate ground-truth evaluation stage. Ground truth is kept separate from the evidence supplied to the analysis pipeline and is used by the evaluator after an audit.

See [docs/architecture.md](docs/architecture.md) for the component map and pipeline details.

## Installation and use

### Option 1: Install the extension from a packaged build

For a packaged extension, follow the installation instructions provided with the release or distribution channel. The extension communicates with the configured AURA service.

### Option 2: Load the extension from source

Requirements:

- Python 3.12 (as used by the project)
- Dependencies from `requirements.txt`
- A Chromium-based browser, such as Google Chrome or Microsoft Edge

From the repository root:

```bash
python -m pip install -r requirements.txt
python -m aura.tools.sync_extension_assets
```

Then:

1. Open `chrome://extensions` in Chrome, or `edge://extensions` in Microsoft Edge.
2. Enable **Developer mode**.
3. Select **Load unpacked**.
4. Choose the repository's `extension/` directory.
5. Open the AURA toolbar action on the tab you want to scan.
6. Open the AI provider settings and configure a supported provider if AI analysis is required. You can also select **Mock AI · Demo**, which does not make an AI-provider request.
7. Select **Scan current page** and inspect the returned findings.

The extension requires an explicit toolbar activation for the tab being scanned. It does not continuously monitor every page in the background.

### Run the API locally

To run the AURA API on your own machine:

```bash
python -m aura.api
```

The local API binds to `127.0.0.1:8765` by default and prints a pairing token. In the extension settings, configure the backend as:

```text
http://127.0.0.1:8765
```

Enter the token generated by the local server. For hosted deployment instructions and environment configuration, see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

### Build an extension package

```bash
python -m aura.tools.package_extension
```

The packaging tool generates the required extension assets and writes a distributable ZIP under `dist/`. See [docs/STORE-LISTING.md](docs/STORE-LISTING.md) for store-listing and submission notes.

## AI providers

The codebase includes provider integrations for Gemini, OpenAI, Anthropic, and Groq, along with an offline `MockAIProvider` for demonstration and tests. Available model identifiers and capabilities are maintained in the project's model configuration.

Provider availability, rate limits, model capabilities, and pricing can change. Configure a provider and model supported by the current project version and the provider's own service.

**Important:** AI analysis is optional. Deterministic accessibility and runtime analysis can still provide findings when AI analysis is disabled or unavailable. UI/UX dimensions that depend on AI analysis should not be interpreted as evaluated when that analysis did not run.

## Benchmarking and evaluation

AURA includes five local Test Lab suites:

1. Accessibility
2. UI/UX
3. Navigation and interaction
4. Responsive layout and runtime
5. Mixed realistic scenarios

The suites contain seeded defects and associated ground-truth annotations. The evaluator compares final AURA findings with the ground truth after the audit and calculates measures such as precision, recall, F1, true positives, false positives, and false negatives.

Ground truth is not intended to be exposed to the AI candidate generator or the verification stage. Evaluation results should always be reported with the tested model/provider, configuration, suite coverage, run details, and limitations. Results from different providers or configurations should not be treated as directly interchangeable without a controlled comparison.

To run the supporting dashboard:

```bash
streamlit run app.py
```

To run the automated tests:

```bash
pytest tests/
```

The repository also contains dedicated extension end-to-end checks and provider checks. Some checks require a locally installed browser; live provider checks require the user's own provider credentials and may consume API quota. Review the relevant test script before running a live check.

## Privacy and security

AURA is designed to collect evidence only for the tab the user explicitly activates and scans. The extension does not require broad access to all websites or continuous background page monitoring.

For the hosted extension workflow, the project privacy documentation describes the following:

- The provider API key is stored by the extension and sent directly to the selected AI provider; the AURA API does not receive that key.
- A viewport screenshot, when used by an image-capable model, is sent from the browser to the selected AI provider rather than uploaded to the AURA API.
- The AURA service receives page evidence needed for verification. The documented hosted configuration keeps audit evidence in memory rather than writing it to disk.
- The extractor excludes form field values and does not collect passwords, cookies, local storage, session storage, or browsing history.

A screenshot may contain information visible on the page. Users should consider the content of the page and the selected provider's terms before enabling image-based AI analysis.

These statements describe the implementation and configuration documented in this repository. Review [PRIVACY.md](PRIVACY.md) and the deployment configuration before operating a modified or self-hosted version.

## Known limitations

AURA has limitations that should be considered when interpreting results:

- The extension attaches after the page has loaded, so runtime errors that occurred during initial page load may not be captured.
- The extension does not perform the same targeted re-interaction step as the Playwright path; some interaction-related AI claims may therefore remain uncertain.
- Iframe and shadow-DOM accessibility targets are not currently scanned or highlighted.
- AURA's findings depend on the evidence available in the scanned viewport and page state.
- AI-generated UI/UX observations can be subjective or incomplete; the verification and materiality stages reduce unsupported claims but do not replace human review.
- AURA is an auditing aid, not a certification that a website is fully accessible, secure, usable, or defect-free.

The architecture documentation maintains further implementation details and limitations.

## Project structure

A simplified view of the repository:

```text
aura/
  agents/          # Orchestration and analysis agents
  analyzers/       # DOM, accessibility, and runtime analysis
  api/             # API endpoints and service configuration
  assistant/       # Finding explanations and Ask AURA
  browser/         # Browser management and interaction policy
  evidence/        # Evidence bundles and correlation
  evaluation/      # Benchmark evaluation and Test Lab runner
  findings/        # Finding models and aggregation
  scoring/         # Score calculation
  verification/    # Evidence verification and materiality rules

extension/         # Manifest V3 browser extension
test_lab/          # Five benchmark suites and ground-truth data
tests/             # Automated and end-to-end tests
docs/              # Architecture, deployment, and store documentation
app.py             # Supporting Streamlit dashboard
```

## Documentation

- [Architecture](docs/architecture.md)
- [Deployment guide](docs/DEPLOYMENT.md)
- [Privacy policy](PRIVACY.md)
- [Store listing and packaging notes](docs/STORE-LISTING.md)

## Contributing and reporting issues

Please open a GitHub issue to report a bug, suggest an improvement, or discuss a contribution. When reporting an issue, include the relevant browser and operating-system versions, steps to reproduce, expected behavior, and sanitized logs where possible. Do not post API keys, access tokens, private page data, or screenshots containing personal information.

## License

A license has not been specified in this README. Check the repository for a `LICENSE` file and confirm the intended license before reusing or redistributing the project.
