import type { ReactNode } from 'react'
import './Landing.css'
import { getToken } from './auth'

/** Where the existing single-page workspace lives. */
export const WORKSPACE_PATH = '/workspace'

/* ---------- Icons (inline, single stroke style) ---------- */

function Icon({ children, size = 22 }: { children: ReactNode; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      {children}
    </svg>
  )
}

const BrainIcon = () => (
  <Icon>
    <path d="M12 5a3 3 0 1 0-5.997.125 4 4 0 0 0-2.526 5.77 4 4 0 0 0 .556 6.588A4 4 0 1 0 12 18Z" />
    <path d="M12 5a3 3 0 1 1 5.997.125 4 4 0 0 1 2.526 5.77 4 4 0 0 1-.556 6.588A4 4 0 1 1 12 18Z" />
    <path d="M12 5v13" />
  </Icon>
)
const KidneyIcon = () => (
  <Icon>
    <path d="M9.5 3.5C6 3.5 4 6.6 4 11.2c0 5 2.3 9.3 6 9.3 2.5 0 3.4-1.9 2.6-3.8-.6-1.4-1.6-2.1-1.6-3.7 0-1.4.9-2 1.7-2.9 1-1.1 1.4-2.6.6-4.2C12.6 4.4 11.3 3.5 9.5 3.5Z" />
    <path d="M12.9 12.1c1.9 0 3.6.3 5.1 1.4M18 13.5c.8.7 1.5 2 2 3.5M18 13.5c.9-.6 1.6-1.6 2-3" />
  </Icon>
)
const LiverIcon = () => (
  <Icon>
    <path d="M3.5 9.5C4.2 6.4 7.4 5 11 5c3.8 0 6.8.4 8.6 1.5 1.3.8 1.2 2.4-.1 3.2-2 1.2-4.2 3.3-6.4 6.2-1.6 2.1-3.7 3.4-5.5 3.1-2.8-.5-4.8-4.6-4.1-9.5Z" />
    <path d="M11 5.2c-.6 2.7-.3 5.4 1.1 8" />
  </Icon>
)
const LungIcon = () => (
  <Icon>
    <path d="M12 3v7.5M12 10.5c-1 .8-2 1.2-2.8 1.2M12 10.5c1 .8 2 1.2 2.8 1.2" />
    <path d="M9.2 6.5C6.3 7 3.5 11 3.5 16.2c0 2.6 1.4 3.8 3.4 3.3l2.3-.6c.8-.2 1.3-.9 1.3-1.7V8.1c0-1-.6-1.7-1.3-1.6Z" />
    <path d="M14.8 6.5c2.9.5 5.7 4.5 5.7 9.7 0 2.6-1.4 3.8-3.4 3.3l-2.3-.6c-.8-.2-1.3-.9-1.3-1.7V8.1c0-1 .6-1.7 1.3-1.6Z" />
  </Icon>
)
const HeartIcon = () => (
  <Icon>
    <path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7Z" />
  </Icon>
)
const ShieldIcon = () => (
  <Icon>
    <path d="M12 3 4.5 6v5.5c0 4.6 3.2 8.4 7.5 9.5 4.3-1.1 7.5-4.9 7.5-9.5V6L12 3Z" />
    <path d="m9 12 2 2 4-4" />
  </Icon>
)
const UsersIcon = () => (
  <Icon>
    <circle cx="9" cy="8" r="3.5" />
    <path d="M2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 14.4c1.8.8 3 2.7 3 5.6" />
  </Icon>
)
const HistoryIcon = () => (
  <Icon>
    <path d="M3 12a9 9 0 1 0 3-6.7L3 8" />
    <path d="M3 3v5h5M12 7v5l3 2" />
  </Icon>
)
const LayersIcon = () => (
  <Icon>
    <path d="m12 3 9 5-9 5-9-5 9-5Z" />
    <path d="m3 13 9 5 9-5" />
  </Icon>
)
const EyeIcon = () => (
  <Icon>
    <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" />
    <circle cx="12" cy="12" r="3" />
  </Icon>
)
const NoteIcon = () => (
  <Icon>
    <path d="M5 4h11l3 3v13H5Z" />
    <path d="M9 10h6M9 14h6M9 18h3" />
  </Icon>
)
const DatabaseIcon = () => (
  <Icon>
    <ellipse cx="12" cy="5.5" rx="7.5" ry="2.5" />
    <path d="M4.5 5.5v13c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-13M4.5 12c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5" />
  </Icon>
)
const ArrowIcon = () => (
  <Icon size={18}>
    <path d="M5 12h14M13 6l6 6-6 6" />
  </Icon>
)

/* ---------- Content (mirrors src/neuro/organs.py) ---------- */

const ORGANS = [
  {
    key: 'brain',
    name: 'Brain',
    modality: 'MRI',
    region: 'Cranial MRI · BraTS 2020',
    icon: <BrainIcon />,
    classes: [
      { name: 'Edema', color: '#3c8c64' },
      { name: 'Enhancing tumor', color: '#dcb43c' },
      { name: 'Non-enhancing core', color: '#b43c3c' },
    ],
    formats: '.h5 .hdf5 .dcm .dicom',
  },
  {
    key: 'kidney',
    name: 'Kidney',
    modality: 'CT',
    region: 'Abdominal CT · KiTS23',
    icon: <KidneyIcon />,
    classes: [
      { name: 'Kidney', color: '#5a82c8' },
      { name: 'Tumor', color: '#dc503c' },
      { name: 'Cyst', color: '#dcb43c' },
    ],
    formats: '.nii .nii.gz .npz .dcm .dicom',
  },
  {
    key: 'liver',
    name: 'Liver',
    modality: 'CT',
    region: 'Abdominal CT · MSD Task03 (LiTS)',
    icon: <LiverIcon />,
    classes: [
      { name: 'Liver', color: '#5aa078' },
      { name: 'Tumor', color: '#dc503c' },
    ],
    formats: '.nii .nii.gz .npz .dcm .dicom',
  },
  {
    key: 'lung',
    name: 'Lung',
    modality: 'CT',
    region: 'Thoracic CT · MSD Task06',
    icon: <LungIcon />,
    classes: [{ name: 'Tumor', color: '#dc503c' }],
    formats: '.nii .nii.gz .npz .dcm .dicom',
  },
  {
    key: 'heart',
    name: 'Heart',
    modality: 'MRI',
    region: 'Cardiac MRI · MSD Task02',
    icon: <HeartIcon />,
    classes: [{ name: 'Left atrium', color: '#c85a8c' }],
    formats: '.nii .nii.gz .npz .dcm .dicom',
  },
]

const STEPS = [
  { title: 'Select organ and modality', body: 'Choose brain or heart MRI, or kidney, liver or lung CT, then drop in a DICOM, NIfTI or HDF5 file. Neuro checks the format before anything runs.' },
  { title: 'Generate an AI draft', body: 'The organ-specific model outlines regions for review and reports pixel counts, the dataset it was trained on and where the region sits on the slice.' },
  { title: 'Clinician reviews and decides', body: 'Compare the overlay with the original scan, then record a decision. The AI draft is a starting point, never the conclusion.' },
]

const FEATURES = [
  { icon: <LayersIcon />, title: 'Multi-organ workflows', body: 'One flow for brain MRI and abdominal or thoracic CT. Each organ has its own model, labels and accepted formats.' },
  { icon: <EyeIcon />, title: 'Overlay comparison', body: 'See the original slice, the segmentation mask and the overlay side by side, with a colour key for every class.' },
  { icon: <NoteIcon />, title: 'Review notes', body: 'Every result comes with plain-language notes and a downloadable summary to attach to your review.' },
  { icon: <DatabaseIcon />, title: 'Dataset and model traceability', body: 'Each draft names its source dataset, such as BraTS, KiTS23 or MSD, along with the file format and scan metadata.' },
  { icon: <HistoryIcon />, title: 'Audit-ready history', body: 'Summaries record the source file, organ, model output and pixel counts, so a decision can be traced back.' },
]

export default function Landing() {
  const signedIn = Boolean(getToken())
  return (
    <div className="lp">
      <a href="#main" className="sr-only">
        Skip to content
      </a>

      <header className="lp-nav">
        <div className="lp-container lp-nav-inner">
          <a href="/" className="lp-wordmark" aria-label="Neuro AI home">
            Neuro <span className="mark">AI</span>
          </a>
          <nav aria-label="Primary">
            <ul className="lp-links">
              <li><a href="#product">Product</a></li>
              <li><a href="#how">How it works</a></li>
              <li><a href="#organs">Organ coverage</a></li>
              <li><a href="#safety">Safety</a></li>
            </ul>
          </nav>
          <div className="lp-nav-cta">
            {signedIn ? (
              <a href={WORKSPACE_PATH} className="lp-btn primary">
                Open workspace
              </a>
            ) : (
              <>
                <a href={WORKSPACE_PATH} className="lp-btn ghost lp-nav-ws">
                  Workspace
                </a>
                <a href="/login" className="lp-btn ghost">
                  Sign in
                </a>
                <a href="/signup" className="lp-btn primary">
                  Sign up
                </a>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main">
        {/* Hero */}
        <section id="product" className="lp-container lp-hero">
          <div>
            <p className="lp-kicker lp-reveal">AI-assisted imaging review</p>
            <h1 className="lp-h1 lp-reveal" style={{ animationDelay: '40ms' }}>
              A clearer first pass through every scan.
            </h1>
            <p className="lp-lead lp-reveal" style={{ animationDelay: '80ms' }}>
              Neuro creates an AI-assisted segmentation draft for clinician review across brain MRI and abdominal and thoracic CT. You get a consistent starting outline, and the decision stays with the clinician.
            </p>
            <div className="lp-hero-actions lp-reveal" style={{ animationDelay: '120ms' }}>
              <a href={WORKSPACE_PATH} className="lp-btn primary lg">
                Try the workspace <ArrowIcon />
              </a>
              <a href="#how" className="lp-btn ghost lg">
                See how it works
              </a>
            </div>
            <ul className="lp-organ-row lp-reveal" style={{ animationDelay: '160ms' }} aria-label="Supported organs">
              {ORGANS.map((o) => (
                <li key={o.key}>
                  {o.name} <span>{o.modality}</span>
                </li>
              ))}
            </ul>
          </div>

          <figure className="lp-preview lp-reveal" style={{ animationDelay: '160ms' }} aria-label="Preview of a brain MRI slice with a flagged region that needs clinician review">
            <div className="lp-preview-card">
              <div className="lp-preview-bar">
                <span>volume_1_slice_68.h5 · Brain MRI</span>
                <span className="lp-status">Needs review</span>
              </div>
              <div className="lp-preview-body">
                <div className="lp-scan">
                  <div className="lp-scan-modes" aria-hidden="true">
                    <span>Original</span>
                    <span className="on">Overlay</span>
                    <span>Mask</span>
                  </div>
                  <div className="lp-scan-frame">
                    <img src="/demos/tumor-a/scan.png" alt="" />
                    <img src="/demos/tumor-a/label.png" alt="" className="mask" />
                    <span className="lp-scan-tag">Draft · needs review</span>
                  </div>
                </div>
                <div className="lp-review">
                  <div>
                    <p className="lp-label">AI review draft</p>
                    <p className="lp-review-title">A region needs clinician review.</p>
                  </div>
                  <dl className="lp-meta">
                    <div>
                      <dt>Marked pixels</dt>
                      <dd>5,040</dd>
                    </div>
                    <div>
                      <dt>Slice coverage</dt>
                      <dd>8.8%</dd>
                    </div>
                    <div>
                      <dt>Image</dt>
                      <dd>240 × 240</dd>
                    </div>
                    <div>
                      <dt>Dataset</dt>
                      <dd>BraTS 2020</dd>
                    </div>
                  </dl>
                  <ul className="lp-legend">
                    {ORGANS[0].classes.map((c) => (
                      <li key={c.name}>
                        <span className="lp-swatch" style={{ background: c.color }} />
                        {c.name}
                      </li>
                    ))}
                  </ul>
                  <div className="lp-clinician">
                    <p><strong>Clinician review</strong></p>
                    <p className="who">Confirm, follow up or dismiss the draft.</p>
                    <div className="lp-decisions" aria-hidden="true">
                      <span className="yes">Confirm</span>
                      <span>Follow-up</span>
                      <span>Dismiss</span>
                    </div>
                  </div>
                </div>
              </div>
              <div className="lp-preview-note">
                <ShieldIcon /> AI-generated draft for clinician review. Not a diagnosis.
              </div>
            </div>
            <figcaption className="lp-caption">Illustrative preview · BraTS 2020 reference slice and label</figcaption>
          </figure>
        </section>

        {/* Organ coverage */}
        <section id="organs" className="lp-section alt">
          <div className="lp-container">
            <div className="lp-section-head split">
              <div>
                <p className="lp-kicker">Organ coverage</p>
                <h2 className="lp-h2">Five organs, one consistent review.</h2>
              </div>
              <p className="lp-section-lead">
                Each organ has its own model, label set and accepted formats, trained on a named public dataset. Reviewers get the same plain-language result for all five.
              </p>
            </div>
            <ul className="lp-organs">
              {ORGANS.map((o) => (
                <li key={o.key} className="lp-organ">
                  <span className="lp-organ-icon">{o.icon}</span>
                  <h3>{o.name}</h3>
                  <p className="mod">{o.region}</p>
                  <ul className="lp-classes" aria-label={`${o.name} finding classes`}>
                    {o.classes.map((c) => (
                      <li key={c.name}>
                        <span className="lp-swatch" style={{ background: c.color }} />
                        {c.name}
                      </li>
                    ))}
                  </ul>
                  <p className="lp-formats">{o.formats}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* How it works */}
        <section id="how" className="lp-section">
          <div className="lp-container">
            <div className="lp-section-head">
              <p className="lp-kicker">From upload to review</p>
              <h2 className="lp-h2">Three steps, with a clinician at the end.</h2>
            </div>
            <ol className="lp-steps">
              {STEPS.map((s, i) => (
                <li key={s.title} className="lp-step">
                  <span className="lp-step-num">{i + 1}</span>
                  <h3>{s.title}</h3>
                  <p>{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Features */}
        <section className="lp-section alt">
          <div className="lp-container">
            <div className="lp-section-head">
              <p className="lp-kicker">What reviewers get</p>
              <h2 className="lp-h2">Built for careful, repeatable review.</h2>
            </div>
            <ul className="lp-features">
              {FEATURES.map((f) => (
                <li key={f.title}>
                  {f.icon}
                  <h3>{f.title}</h3>
                  <p>{f.body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Safety */}
        <section id="safety" className="lp-section lp-safety">
          <div className="lp-container">
            <div className="lp-section-head">
              <p className="lp-kicker">Trust and safety</p>
              <h2 className="lp-h2">The model drafts. People decide.</h2>
            </div>
            <ul className="lp-principles">
              <li>
                <ShieldIcon />
                <h3>Decision support, not diagnosis</h3>
                <p>Every output is labelled as an AI review draft. Neuro does not report disease, urgency or treatment advice.</p>
              </li>
              <li>
                <UsersIcon />
                <h3>Human review stays in the loop</h3>
                <p>A qualified clinician reviews the full study and makes every decision. The draft only speeds up the first pass.</p>
              </li>
              <li>
                <HistoryIcon />
                <h3>Every action can be traced</h3>
                <p>Results name the source file, organ, dataset and model output, so every review can be followed back to its inputs.</p>
              </li>
            </ul>
            <p className="lp-fineprint">
              Neuro is a research and decision-support tool. It is not a medical device, it does not guarantee accuracy, and it must not be the sole basis for any clinical decision.
            </p>
          </div>
        </section>

        {/* CTA */}
        <section className="lp-section">
          <div className="lp-container">
            <div className="lp-cta">
              <div>
                <h2>See a review draft in under a minute.</h2>
                <p>Create a free workspace account, then try the sample BraTS cases or upload your own scan.</p>
              </div>
              <div className="lp-hero-actions" style={{ marginTop: 0 }}>
                <a href="/signup" className="lp-btn primary lg">
                  Create an account <ArrowIcon />
                </a>
                <a href="/login" className="lp-btn ghost lg">
                  Sign in
                </a>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="lp-footer">
        <div className="lp-container lp-footer-grid">
          <div>
            <a href="/" className="lp-wordmark">
              Neuro <span className="mark">AI</span>
            </a>
            <p>AI-assisted segmentation drafts for clinician review across brain, heart, kidney, liver and lung imaging.</p>
          </div>
          <nav aria-label="Product">
            <h4>Product</h4>
            <ul>
              <li><a href={WORKSPACE_PATH}>Workspace</a></li>
              <li><a href="/signup">Create an account</a></li>
              <li><a href="/login">Sign in</a></li>
              <li><a href="#organs">Organ coverage</a></li>
              <li><a href="#how">How it works</a></li>
            </ul>
          </nav>
          <nav aria-label="Resources">
            <h4>Resources</h4>
            <ul>
              <li><a href="#how">Documentation</a></li>
              <li><a href="#safety">Model evaluation</a></li>
              <li><a href="#product">Release notes</a></li>
            </ul>
          </nav>
          <nav aria-label="Legal">
            <h4>Legal</h4>
            <ul>
              <li><a href="#safety">Privacy</a></li>
              <li><a href="#safety">Disclaimer</a></li>
            </ul>
          </nav>
        </div>
        <div className="lp-container lp-disclaimer">
          <strong>Disclaimer:</strong> Neuro provides AI-generated drafts for clinician review only. It is not intended to diagnose, treat or prevent any disease.
        </div>
      </footer>
    </div>
  )
}
