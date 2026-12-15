# Lovable build prompt — Neuro

Build a polished, production-quality responsive web app called **Neuro**. Neuro is a clinician-facing AI-assisted medical imaging review platform. It helps teams upload scans, inspect model-generated segmentation overlays, compare findings, and maintain an accountable review history. The AI is an assistant, not a doctor: every relevant screen must make human review and the non-diagnostic nature of the output clear.

Use the following as the product and design brief. Generate the UI with realistic sample data and working client-side interactions, not empty placeholder boxes.

## Product positioning

Neuro helps radiology and clinical teams move from scan to review draft faster and more consistently. It supports multiple organs and modalities:

- Brain — MRI — tumor-related tissue such as edema, enhancing tumor, and non-enhancing core
- Kidney — CT — kidney, tumor, and cyst
- Liver — CT — liver and tumor
- Lung — CT — tumor

Do not make the brand or interface feel brain-only. The brain can be the first featured workflow, but kidney, liver, and lung must appear as equal first-class organ options throughout the landing page, dashboard, organ picker, feature sections, and sample analytics.

Use plain language. Prefer “AI review draft”, “flagged region”, and “needs clinician review” over definitive or diagnostic claims. Never say that Neuro detects cancer, replaces clinicians, or guarantees accuracy.

## Visual direction

Create a calm, editorial clinical product aesthetic: precise, trustworthy, warm, and human. Avoid the generic blue healthcare SaaS look and avoid a dark sci-fi AI dashboard.

### Color system

Use Jungle Green and Calcutta as the core theme colors:

- Jungle Green: `#2E6B4F` — primary actions, active states, key data emphasis
- Deep Jungle: `#173C2C` — headings, navigation, high-contrast text
- Soft Jungle: `#DCEBE2` — selected surfaces, soft badges, charts
- Calcutta: `#F4F0E8` — warm page background and large editorial surfaces
- Calcutta White: `#FCFBF7` — cards and elevated workspaces
- Ink: `#1B241F` — primary body text
- Muted Ink: `#68736C` — secondary text
- Amber: `#C8943D` — attention/review-needed state
- Coral: `#C96858` — errors and destructive actions only

Use CSS variables/design tokens for every color, radius, shadow, spacing scale, and motion curve. Keep contrast accessible. Use subtle borders and soft shadows; avoid heavy gradients, excessive glassmorphism, neon colors, and giant decorative blobs.

### Typography and layout

- Use a refined serif or humanist display face for major headlines and a highly legible sans-serif for UI and body copy.
- Use generous whitespace, strong hierarchy, compact data labels, and restrained rounded corners (8–16px).
- Use a 12-column desktop grid and a single-column mobile layout.
- The app shell should feel like a real clinical workspace: persistent left sidebar on desktop, compact top bar and slide-over navigation on mobile.
- Use organ-specific visual accents sparingly, while keeping Jungle Green as the platform anchor.

## Pages and routes

Create these routes with a shared app shell where appropriate:

### 1. Public landing page — `/`

Build a confident landing page for a clinical/research audience.

Include:

- Navigation: Neuro wordmark, Product, How it works, Organ coverage, Safety, Sign in, and a primary “Open workspace” button
- Hero headline: “A clearer first pass through every scan.”
- Supporting copy explaining that Neuro creates an AI-assisted segmentation draft for clinician review across brain MRI and abdominal/thoracic CT
- Primary CTA: “Try the workspace”; secondary CTA: “See how it works”
- A visual product preview showing a scan viewer with an overlay, a “Needs review” status, confidence/coverage metadata, and a clinician review panel. It should look like a real image-analysis workspace, not a generic chart.
- Organ coverage section with four equal cards: Brain, Kidney, Liver, Lung. Each card should show modality, example finding classes, and a distinct but restrained organ illustration or scan-inspired thumbnail.
- “From upload to review” three-step section: Select organ and modality → Generate an AI draft → Clinician reviews and records a decision
- Feature section covering multi-organ workflows, overlay comparison, review notes, dataset/model traceability, and audit-ready history
- Trust/safety section with clear language: “Decision support, not diagnosis”, “Human review stays in the loop”, “Every action can be traced”
- A compact CTA band and a footer with product links, documentation, privacy, and disclaimer

### 2. Login — `/login`

Create a clean split layout: a focused sign-in form on Calcutta White and a quiet Jungle Green editorial panel with a short product statement and one scan-review visual.

Include email, password, “Remember me”, “Forgot password?”, sign-in button, SSO button, link to sign up, inline validation, loading state, and an accessible error state. Do not make the illustration compete with the form.

### 3. Sign up — `/signup`

Create a short, reassuring account creation flow with name, work email, organization, role, password, terms checkbox, optional SSO, and link back to login. Add a small “What you can review” organ coverage row for Brain, Kidney, Liver, and Lung.

Include a progress treatment if the flow is multi-step, but keep it lightweight. Clearly communicate that this is a workspace/demo account and that outputs require clinical review.

### 4. Dashboard — `/dashboard`

Design the main authenticated workspace.

Sidebar navigation:

- Overview
- New review
- Cases
- Organ models
- Audit trail
- Settings

Dashboard content:

- Greeting and “New review” primary action
- Status strip: scans reviewed this week, awaiting review, average review time, models available
- Recent cases table with case ID, organ, modality, status, last updated, reviewer, and action
- Organ model availability card showing Brain/MRI, Kidney/CT, Liver/CT, and Lung/CT with statuses such as Ready, Processing, or Needs attention
- Review queue card with priority labels and “Continue review” actions
- Small activity timeline showing recent uploads, model runs, reviewer decisions, and exports
- Empty states for new workspaces that are useful and welcoming, with a sample-case option

Use realistic sample cases and varied organ labels so the page visibly communicates multi-organ coverage.

### 5. New review / scan workspace — `/review/new`

Create the primary workflow screen.

- Step 1: choose organ with four prominent selectable cards; show modality and accepted formats
- Step 2: upload scan via drag-and-drop and file picker; show file name, size, format, progress, cancel, and validation errors
- Step 3: run the AI review draft with a clear disclaimer
- Show model status, selected model version, dataset/provenance metadata, and a non-blocking processing state

After processing, show a review viewer with:

- Scan image and segmentation overlay
- Toggle buttons for Original, Overlay, and Mask
- Opacity control
- Slice navigator for multi-slice data
- Legend that changes with the selected organ: e.g. edema/enhancing tumor for brain, tumor/cyst for kidney, tumor for liver and lung
- Findings panel with “Needs clinician review” or “No suspicious region detected by the model” wording
- Pixel/area summary, model confidence presented carefully as an estimate, and model version
- Clinician actions: Confirm finding, Mark for follow-up, Dismiss draft, Add note, Export review
- Persistent disclaimer: “AI-generated draft for clinician review. Not a diagnosis.”

After the analysis is complete, provide a prominent **“Generate report”** action that opens a formal report view. The report should follow the structure and calm, document-like hierarchy of the supplied neurological/neurosurgical sample report in `data/Neurological-and-neurosurgical-sample-report-1.pdf`. Treat that PDF as a layout and information-architecture reference, not as text to copy verbatim and not as a diagnostic template for unsupported claims.

### 5a. Analysis report — `/cases/:caseId/report`

Create a polished report page that can be viewed in the app, printed, or exported as PDF. It should feel like a specialist review document rather than a dashboard card. Keep the report readable on screen and A4/Letter-friendly when printed.

Use this report order:

1. **Report heading and metadata**
   - “AI-assisted imaging review report”
   - Report date and time
   - Case ID / study ID
   - Referring clinician and organization, when available
   - Patient identifier or pseudonym, age/sex if provided, and species only when the workspace is configured for veterinary use
   - Organ scanned and modality: Brain/MRI, Kidney/CT, Liver/CT, or Lung/CT
   - Study type, source format, and requested service/priority
   - Model name/version and analysis timestamp

2. **Relevant clinical history, clinical findings and diagnostic test results**
   - A clearly labeled editable section for the referring team’s history and context
   - If no context was supplied, show “No clinical history provided” rather than inventing details
   - Keep clinical history visually separate from AI-generated content

3. **Report**
   - A short opening sentence acknowledging the submitted study and patient/case identifier
   - A concise summary of the analyzed study, including organ, modality, number of images/slices reviewed, and whether the model completed successfully

4. **Main findings**
   - A narrative findings section generated from the structured analysis data, with an editable text area for clinician revision
   - A compact findings table showing finding class, location/region, estimated size or pixel/area measurement where available, and review status
   - Use careful language such as “The model marked…”, “The overlay shows…”, and “This region requires clinician review.”
   - Never transform a segmentation into a definitive diagnosis, stage, prognosis, or treatment recommendation
   - If no finding is detected, say that no suspicious region was detected by the model in the analyzed images and explicitly note that this does not exclude disease or replace full clinical review

5. **Conclusion & recommendations**
   - Show a concise AI draft conclusion based only on available analysis data
   - Include clinician-editable recommendations such as “Correlate with the complete study and clinical findings” and “Consider specialist review” when appropriate
   - Provide clear actions: Edit report, Confirm clinician review, Request second review, Export PDF
   - Use a visible label: “Draft generated with AI — clinician verification required”
   - Do not invent treatment plans or urgent-care instructions; any clinician-authored recommendation must be distinguishable from model output

6. **Figures and annotated images**
   - Include the original scan, segmentation overlay, and mask as numbered figures (for example, “Figure 1 — Axial CT with model overlay”)
   - Support side-by-side and stacked layouts depending on viewport width
   - Preserve the viewer legend and organ-specific class colors in every figure
   - Add a short editable caption and optional location/sequence label for each figure
   - Include the slice index or image identifier so every statement can be traced back to the image

7. **Report footer and provenance**
   - Report status: Draft, Clinician reviewed, or Final
   - Reviewer name, role, and sign-off timestamp
   - Model version, dataset/provenance, input file identifier, and export timestamp
   - A concise disclaimer: “This report contains an AI-generated imaging review draft. It is not a diagnosis and must be verified by a qualified clinician in the context of the complete study and patient history.”
   - Add page numbers and a restrained Neuro footer in exported/print layouts

Report interactions:

- Add a report preview mode and an edit mode; edits must be clearly marked as clinician-authored
- Autosave report edits with a visible save state
- Keep a revision history showing who changed the report, what changed, and when
- Export a clean PDF with the same section order, figures, captions, metadata, and disclaimer
- Print CSS should hide application navigation, controls, and editing affordances while preserving the report header, content, figures, and footer
- Include loading, generation failure, missing-data, unsaved-changes, and export-success states
- Add the generated report event to the Audit Trail, including report version and actor

### 6. Cases — `/cases`

Create a searchable/filterable case library with table and card views. Filters should include organ, modality, status, reviewer, and date. Include a case detail route/modal with the scan summary, overlay preview, notes, decision history, and export action.

### 7. Audit trail — `/audit-trail`

Make this a first-class page, not a hidden admin afterthought. It should communicate accountability and traceability.

Include:

- Page header explaining that the trail records meaningful actions taken on scans and AI review drafts
- Search and filters for date range, user, action, organ, case ID, and status
- A dense but readable chronological table/timeline with timestamp, actor, action, case, organ, model version, and metadata
- Example events: scan uploaded, model run started, model run completed, overlay viewed, note added, finding confirmed, review dismissed, export created, and permissions changed
- Expandable event details with before/after values where appropriate
- Export audit log button with a confirmation state
- Clear empty, loading, and error states

### 8. Organ models — `/models`

Show four equal model cards for Brain, Kidney, Liver, and Lung. Each card includes modality, supported input formats, finding classes, model status, last evaluated date, and a “View details” action. Include a comparison/coverage summary and a clear research/demo label where appropriate.

### 9. Settings — `/settings`

Use tabbed settings for Profile, Organization, Notifications, Team access, and Data & privacy. Include role-based access language and a confirmation dialog for destructive actions.

## Reusable components

Build a coherent component system and reuse it across pages:

- App shell with responsive sidebar and breadcrumbs
- Wordmark and organ-aware navigation
- Buttons: primary, secondary, ghost, destructive; include loading and disabled states
- Status badge with semantic variants: Ready, Processing, Needs review, Reviewed, Attention
- Organ selector/card with icon or scan-inspired thumbnail
- Scan upload dropzone with progress and validation states
- Scan viewer frame with overlay/mask toggles and legend
- Metric card with label, value, trend, and supporting context
- Cases table with sortable columns and responsive mobile treatment
- Filter bar and date-range control
- Timeline/audit event item
- Notes composer and review decision controls
- Toast, tooltip, popover, modal, confirmation dialog, skeleton loader, empty state, and error state
- Accessible form fields with inline validation and clear focus states

Use Lucide icons or another consistent icon library. Do not mix unrelated icon styles or use emoji as interface icons.

## Interaction and motion rules

Keep motion purposeful and restrained. Use the following tokens:

```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);
  --ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
  --ease-drawer: cubic-bezier(0.32, 0.72, 0, 1);
}
```

- Use CSS transitions for ordinary UI feedback; animate only `transform` and `opacity` for movement.
- Never use `transition: all`, `ease-in`, or an entrance from `scale(0)`.
- Keep interface animations under 300ms. Use roughly 120–180ms for button feedback and 180–240ms for popovers/drawers.
- Gate hover-only effects with `@media (hover: hover) and (pointer: fine)`.
- Use a subtle `transform: scale(0.97)` press state on buttons and other pressable controls.
- Give popovers/dropdowns a transform origin toward their trigger; modals may remain centered.
- Do not animate frequently repeated keyboard actions or data table interactions.
- Add `prefers-reduced-motion` handling that reduces duration and distance while preserving state clarity.
- Use small 30–80ms stagger only for occasional landing-page reveals, never for dense dashboard rows.

## Accessibility, states, and responsiveness

- Meet WCAG AA contrast where possible.
- Use semantic HTML, keyboard navigation, visible focus rings, labels, and accessible dialog behavior.
- Every form needs idle, focus, error, disabled, submitting, and success states.
- Every data-driven view needs loading skeletons, empty states, and recoverable error states.
- Do not rely on color alone for review status or segmentation classes; pair color with text and/or icons.
- Ensure the scan viewer and tables remain usable at tablet and mobile widths.
- Keep important disclaimers visible without being alarmist.

## Technical expectations

- Use React and TypeScript with a clean component structure.
- Use a modern utility/CSS approach and keep design tokens centralized.
- Use mock data and local state so all flows are demonstrable without a backend.
- Keep API integration points easy to replace later; model responses should be represented by typed objects.
- Use realistic sample scan thumbnails/visualizations where assets are needed; do not use unrelated stock photos of doctors or brains.
- Make all primary navigation links and key actions work, including sign-in/sign-up transitions, organ selection, filters, viewer toggles, review decisions, notes, and audit trail filtering.

## Definition of done

The result should feel like a thoughtful, trustworthy medical imaging product that someone could demo immediately. It must have a strong landing page plus working-looking Login, Sign up, Dashboard, New Review, Cases, Audit Trail, Organ Models, and Settings routes. Brain, kidney, liver, and lung coverage must be equally visible, and the interface must consistently reinforce that AI outputs are review drafts requiring a clinician.
