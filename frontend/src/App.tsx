import { useCallback, useEffect, useMemo, useState, type DragEvent } from 'react'
import './App.css'

type Health = {
  status: string
  model_loaded: boolean
  device: string
  models_loaded?: Record<string, boolean>
}

type OrganClass = {
  id: number
  name: string
  color: string
  finding: boolean
}

type Organ = {
  key: string
  display_name: string
  modality: string
  dataset: string
  upload_formats: string[]
  classes: OrganClass[]
}

/** Mirrors src/neuro/organs.py; used until /organs answers, so demos work offline. */
const FALLBACK_ORGANS: Organ[] = [
  {
    key: 'brain',
    display_name: 'Brain',
    modality: 'MR',
    dataset: 'BraTS 2020',
    upload_formats: ['.h5', '.hdf5', '.dcm', '.dicom'],
    classes: [
      { id: 1, name: 'Necrotic / non-enhancing core', color: '#b43c3c', finding: true },
      { id: 2, name: 'Edema', color: '#3c8c64', finding: true },
      { id: 3, name: 'Enhancing tumor', color: '#dcb43c', finding: true },
    ],
  },
  {
    key: 'kidney',
    display_name: 'Kidney',
    modality: 'CT',
    dataset: 'KiTS23',
    upload_formats: ['.nii', '.nii.gz', '.npz', '.dcm', '.dicom'],
    classes: [
      { id: 1, name: 'Kidney', color: '#5a82c8', finding: false },
      { id: 2, name: 'Tumor', color: '#dc503c', finding: true },
      { id: 3, name: 'Cyst', color: '#dcb43c', finding: true },
    ],
  },
  {
    key: 'liver',
    display_name: 'Liver',
    modality: 'CT',
    dataset: 'MSD Task03 Liver (LiTS)',
    upload_formats: ['.nii', '.nii.gz', '.npz', '.dcm', '.dicom'],
    classes: [
      { id: 1, name: 'Liver', color: '#5aa078', finding: false },
      { id: 2, name: 'Tumor', color: '#dc503c', finding: true },
    ],
  },
  {
    key: 'lung',
    display_name: 'Lung',
    modality: 'CT',
    dataset: 'MSD Task06 Lung',
    upload_formats: ['.nii', '.nii.gz', '.npz', '.dcm', '.dicom'],
    classes: [
      { id: 1, name: 'Tumor', color: '#dc503c', finding: true },
    ],
  },
  {
    key: 'heart',
    display_name: 'Heart',
    modality: 'MR',
    dataset: 'MSD Task02 Heart',
    upload_formats: ['.nii', '.nii.gz', '.npz', '.dcm', '.dicom'],
    classes: [
      { id: 1, name: 'Left atrium', color: '#c85a8c', finding: false },
    ],
  },
]

const MODALITY_LABEL: Record<string, string> = { MR: 'MRI', CT: 'CT' }

type PredictResponse = {
  source: string
  organ?: string
  dataset: string
  organism: string
  organism_basis: string
  image_size: number[]
  class_pixel_counts: Record<string, number>
  finding_pixel_count?: number
  has_ground_truth: boolean
  gt_class_pixel_counts?: Record<string, number> | null
  image_png_base64: string
  mask_png_base64: string
  overlay_png_base64: string
  source_format?: string
  metadata?: Record<string, string>
}

type DemoCase = {
  id: string
  organ: string
  title: string
  source: string
  summary: string
  where: string
  nerdy: string
  has_tumor: boolean
  source_dataset?: string
  license?: string
  /** Prepared slice the visitor can download and upload to /predict. */
  sample_file?: string
  images: {
    scan: string
    label: string
    overlay: string
  }
}

/** Offline fallback; scripts/export_organ_demos.py writes /demos/index.json with every organ. */
const DEMO_CASES: DemoCase[] = [
  {
    id: 'clear',
    organ: 'brain',
    source_dataset: 'BraTS 2020',
    title: 'Clear reference',
    source: 'volume_1_slice_10.h5',
    summary: 'No tumor pixels are marked in this slice\u2019s reference label. Demo verdict: clear for this cut.',
    where: 'Nowhere on this slice: the reference label contains no marked tumor pixels. A clear single cut does not mean the full scan is clear.',
    nerdy: '240 \u00d7 240 pixels \u00b7 4 MRI channels (T1, T1ce, T2, FLAIR) \u00b7 0 / 57,600 tumor-labeled pixels.',
    has_tumor: false,
    images: {
      scan: '/demos/clear/scan.png',
      label: '/demos/clear/label.png',
      overlay: '/demos/clear/overlay.png',
    },
  },
  {
    id: 'tumor-a',
    organ: 'brain',
    source_dataset: 'BraTS 2020',
    title: 'Tumor example A',
    source: 'volume_1_slice_68.h5',
    summary: 'The expert reference label marks tumor tissue on this slice.',
    where: 'On the displayed slice, the labeled region sits around the center and extends toward the right side of the image.',
    nerdy: '240 \u00d7 240 pixels \u00b7 5,040 labeled pixels (8.8%) \u00b7 label centroid at x=52%, y=39% of the displayed image \u00b7 3 non-background label classes.',
    has_tumor: true,
    images: {
      scan: '/demos/tumor-a/scan.png',
      label: '/demos/tumor-a/label.png',
      overlay: '/demos/tumor-a/overlay.png',
    },
  },
  {
    id: 'tumor-b',
    organ: 'brain',
    source_dataset: 'BraTS 2020',
    title: 'Tumor example B',
    source: 'volume_40_slice_56.h5',
    summary: 'The expert reference label marks tumor tissue on this slice.',
    where: 'On the displayed slice, the labeled region is left of center and extends across the middle.',
    nerdy: '240 \u00d7 240 pixels \u00b7 4,881 labeled pixels (8.5%) \u00b7 label centroid at x=29%, y=53% of the displayed image \u00b7 3 non-background label classes.',
    has_tumor: true,
    images: {
      scan: '/demos/tumor-b/scan.png',
      label: '/demos/tumor-b/label.png',
      overlay: '/demos/tumor-b/overlay.png',
    },
  },
]

const API_BASE = import.meta.env.VITE_API_URL ?? '/api'

async function apiErrorMessage(response: Response): Promise<string> {
  const body = await response.text()
  if (!body) return `The scan could not be checked (HTTP ${response.status}).`
  try {
    const parsed = JSON.parse(body) as { detail?: unknown }
    if (typeof parsed.detail === 'string') return parsed.detail
  } catch {
    // Proxies may return plain text instead of FastAPI's JSON error shape.
  }
  return body
}

/** Ignore tiny speckles — need a real blob of “suspicious” tissue. */
const TUMOR_PIXEL_THRESHOLD = 80

function b64Src(b64: string) {
  return `data:image/png;base64,${b64}`
}

function escapeHtml(value: string) {
  return value.replace(/[&<>"']/g, (character) => {
    const entities: Record<string, string> = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;',
    }
    return entities[character]
  })
}

/** Pixels in "finding" classes (tumor, cyst…), not the normal organ outline. */
function tumorPixelCount(result: PredictResponse): number {
  if (typeof result.finding_pixel_count === 'number') return result.finding_pixel_count
  return Object.entries(result.class_pixel_counts).reduce((sum, [cls, n]) => {
    if (cls === '0') return sum
    return sum + n
  }, 0)
}

function verdictFromResult(result: PredictResponse, organ: Organ): {
  found: boolean
  headline: string
  detail: string
} {
  if (!organ.classes.some((c) => c.finding)) {
    // Anatomy-only model (heart): it outlines a structure, it does not flag lesions.
    const outlined = Object.entries(result.class_pixel_counts).some(
      ([cls, n]) => cls !== '0' && n > 0,
    )
    const names = organ.classes.map((c) => c.name.toLowerCase()).join(', ')
    return {
      found: false,
      headline: outlined ? `Outlined the ${names}.` : `No ${names} found on this slice.`,
      detail:
        'This model segments normal anatomy, not disease. The outline is a measurement aid for clinician review, not a diagnosis.',
    }
  }
  const tumorPx = tumorPixelCount(result)
  if (tumorPx >= TUMOR_PIXEL_THRESHOLD) {
    return {
      found: true,
      headline: 'A region needs clinician review.',
      detail:
        'The model marked a region that may contain tumor-related tissue. This is a draft finding, not a diagnosis or an urgency decision.',
    }
  }
  return {
    found: false,
    headline: 'No suspicious region detected by the model.',
    detail:
      'The model did not mark enough pixels to pass the demo threshold. A clinician must still review the full study.',
  }
}

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [apiStatus, setApiStatus] = useState<'checking' | 'ready' | 'offline'>('checking')
  const [healthTick, setHealthTick] = useState(0)
  const [file, setFile] = useState<File | null>(null)
  const [drag, setDrag] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<PredictResponse | null>(null)
  const [demoCase, setDemoCase] = useState<DemoCase | null>(null)
  const [organs, setOrgans] = useState<Organ[]>(FALLBACK_ORGANS)
  const [organKey, setOrganKey] = useState('brain')
  const [demos, setDemos] = useState<DemoCase[]>(DEMO_CASES)
  const organ = organs.find((o) => o.key === organKey) ?? organs[0]
  const organName = organ.display_name.toLowerCase()
  const scanLabel = `${organName} ${MODALITY_LABEL[organ.modality] ?? organ.modality}`
  const organReady = health?.models_loaded
    ? Boolean(health.models_loaded[organ.key])
    : Boolean(health?.model_loaded && organ.key === 'brain')

  const organDemos = demos.filter((d) => d.organ === organ.key)

  useEffect(() => {
    // Static file, no API needed: sample cases for every organ.
    fetch('/demos/index.json')
      .then((r) => (r.ok ? (r.json() as Promise<DemoCase[]>) : null))
      .then((list) => {
        if (list && list.length > 0) setDemos(list)
      })
      .catch(() => {
        // Keep the built-in brain samples.
      })
  }, [])

  useEffect(() => {
    if (apiStatus !== 'ready') return
    fetch(`${API_BASE}/organs`)
      .then((r) => (r.ok ? (r.json() as Promise<Organ[]>) : null))
      .then((list) => {
        if (list && list.length > 0) setOrgans(list)
      })
      .catch(() => {
        // Older API without /organs: stay on the brain-only fallback.
      })
  }, [apiStatus])

  useEffect(() => {
    let cancelled = false
    const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))

    ;(async () => {
      let attempt = 0
      while (!cancelled) {
        attempt += 1
        setApiStatus((prev) => (prev === 'ready' ? prev : 'checking'))
        try {
          const ctrl = new AbortController()
          const timer = setTimeout(() => ctrl.abort(), 60_000)
          const r = await fetch(`${API_BASE}/health`, { signal: ctrl.signal })
          clearTimeout(timer)
          if (!r.ok) throw new Error(`API ${r.status}`)
          const h = (await r.json()) as Health
          if (cancelled) return
          setHealth(h)
          setApiStatus(h.status === 'ok' ? 'ready' : 'offline')
          if (h.status === 'ok') return
        } catch {
          if (cancelled) return
          setHealth(null)
          setApiStatus('offline')
        }
        await sleep(Math.min(4_000 + attempt * 2_000, 15_000))
      }
    })()

    return () => {
      cancelled = true
    }
  }, [healthTick])

  const verdict = useMemo(
    () =>
      result
        ? verdictFromResult(result, organ)
        : demoCase
          ? {
              found: demoCase.has_tumor,
              headline: demoCase.title,
              detail: demoCase.summary,
            }
          : null,
    [result, demoCase, organ],
  )

  const onFiles = useCallback((list: FileList | null) => {
    const next = list?.[0] ?? null
    setError(null)
    setResult(null)
    setDemoCase(null)
    if (!next) {
      setFile(null)
      return
    }
    const lower = next.name.toLowerCase()
    if (!organ.upload_formats.some((extension) => lower.endsWith(extension))) {
      setError(
        `Unsupported file for the ${organ.display_name.toLowerCase()} model. Choose one of: ${organ.upload_formats.join(', ')}.`,
      )
      setFile(null)
      return
    }
    setFile(next)
  }, [organ])

  const runPredict = useCallback(async () => {
    if (!file) return
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      const body = new FormData()
      body.append('file', file)
      body.append('organ', organ.key)
      const res = await fetch(`${API_BASE}/predict`, {
        method: 'POST',
        body,
      })
      if (!res.ok) {
        throw new Error(await apiErrorMessage(res))
      }
      const data = (await res.json()) as PredictResponse
      setResult(data)
      setDemoCase(null)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not check this scan, is the helper service running?',
      )
    } finally {
      setBusy(false)
    }
  }, [file, organ.key])

  const printReport = useCallback(() => {
    if (!result && !demoCase) return
    const reportWindow = window.open('', '_blank')
    if (!reportWindow) {
      setError('The report window was blocked. Allow pop-ups for Neuro and try again.')
      return
    }

    const generatedAt = new Date().toLocaleString()
    const source = result?.source ?? demoCase?.source ?? 'Sample case'
    const format =
      result?.source_format ??
      (demoCase?.organ === 'brain' ? 'BraTS HDF5 sample' : demoCase ? 'Prepared slice sample' : 'Research image')
    const dataset = result?.dataset ?? `${demoCase?.source_dataset ?? organ.dataset} reference case`
    const imageSize = result?.image_size
      ? result.image_size.join(' × ')
      : demoCase?.organ === 'brain'
        ? '240 × 240 pixels'
        : '256 × 256 pixels'
    const highlightedPixels = result ? tumorPixelCount(result).toLocaleString() : 'Reference label'
    const findingText = verdict?.found
      ? 'The model marked a region that requires clinician review.'
      : 'No suspicious region was detected by the model threshold in the analyzed image.'
    const conclusionText = verdict?.found
      ? 'The displayed segmentation is an AI-generated review draft. Correlate the marked region with the complete study, clinical history, and specialist interpretation.'
      : 'No suspicious region was detected in this displayed image by the model threshold. This does not exclude disease and does not replace review of the complete study.'
    const clinicalHistory = demoCase
      ? `Reference case: ${demoCase.summary}`
      : 'No clinical history was provided with this analysis.'
    const scanImage = demoCase ? demoCase.images.scan : b64Src(result!.image_png_base64)
    const maskImage = demoCase ? demoCase.images.label : b64Src(result!.mask_png_base64)
    const overlayImage = demoCase ? demoCase.images.overlay : b64Src(result!.overlay_png_base64)
    const classRows = organ.classes
      .map(
        (item) => `<tr><td>${escapeHtml(item.name)}</td><td>${item.finding ? 'Finding class' : 'Normal anatomy'}</td><td>${item.finding ? 'Review if marked' : 'Reference outline'}</td></tr>`,
      )
      .join('')

    reportWindow.document.write(`<!doctype html>
      <html><head><title>Neuro imaging review report</title>
      <style>
        @page { size: A4; margin: 18mm 16mm; }
        :root { color: #1b241f; font-family: Arial, sans-serif; }
        body { margin: 0; line-height: 1.5; font-size: 11px; }
        header { border-bottom: 2px solid #2e6b4f; padding-bottom: 14px; margin-bottom: 18px; }
        h1 { color: #173c2c; font: 700 25px Georgia, serif; margin: 0 0 4px; }
        h2 { color: #173c2c; font: 700 16px Georgia, serif; margin: 22px 0 8px; border-bottom: 1px solid #dcebe2; padding-bottom: 4px; }
        h3 { color: #173c2c; font-size: 12px; margin: 14px 0 5px; }
        p { margin: 5px 0; }
        .eyebrow { color: #2e6b4f; font-size: 10px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
        .meta { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px 18px; background: #f4f0e8; padding: 12px; }
        .meta span { display: block; color: #68736c; font-size: 9px; text-transform: uppercase; letter-spacing: .06em; }
        .meta strong { display: block; font-size: 11px; font-weight: 600; }
        .finding { border-left: 4px solid #c8943d; background: #fff8ed; padding: 10px 12px; }
        .conclusion { border-left: 4px solid #2e6b4f; background: #edf5ef; padding: 10px 12px; }
        table { width: 100%; border-collapse: collapse; margin-top: 8px; }
        th, td { border: 1px solid #d9e1db; padding: 6px 8px; text-align: left; }
        th { background: #f4f0e8; color: #173c2c; font-size: 10px; }
        .figures { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
        figure { margin: 0; break-inside: avoid; }
        figure img { display: block; width: 100%; aspect-ratio: 1; object-fit: contain; background: #101713; border: 1px solid #d9e1db; }
        figcaption { color: #68736c; font-size: 9px; margin-top: 4px; }
        footer { border-top: 1px solid #d9e1db; margin-top: 24px; padding-top: 8px; color: #68736c; font-size: 9px; }
        .signature { margin-top: 18px; }
        @media print { .no-print { display: none; } }
      </style></head><body>
      <header><div class="eyebrow">Neuro · AI-assisted imaging review</div><h1>Imaging review report</h1><p>Generated ${escapeHtml(generatedAt)} · Status: Draft — clinician verification required</p></header>
      <section class="meta">
        <div><span>Case / source</span><strong>${escapeHtml(source)}</strong></div>
        <div><span>Organ</span><strong>${escapeHtml(organ.display_name)}</strong></div>
        <div><span>Modality</span><strong>${escapeHtml(MODALITY_LABEL[organ.modality] ?? organ.modality)}</strong></div>
        <div><span>Input format</span><strong>${escapeHtml(format)}</strong></div>
        <div><span>Dataset</span><strong>${escapeHtml(dataset)}</strong></div>
        <div><span>Image size</span><strong>${escapeHtml(imageSize)}</strong></div>
      </section>
      <h2>Relevant clinical history, clinical findings and diagnostic test results</h2>
      <p>${escapeHtml(clinicalHistory)}</p>
      <h2>Report</h2>
      <p>Thank you for submitting this ${escapeHtml(MODALITY_LABEL[organ.modality] ?? organ.modality)} study for AI-assisted review. The analysis covers the displayed ${escapeHtml(organ.display_name.toLowerCase())} image and produces a segmentation draft for qualified clinician review.</p>
      <h2>Main findings</h2>
      <div class="finding"><strong>${escapeHtml(verdict?.headline ?? 'Review completed')}</strong><p>${escapeHtml(findingText)}</p></div>
      <table><thead><tr><th>Segmentation class</th><th>Type</th><th>Interpretation</th></tr></thead><tbody>${classRows}</tbody></table>
      <p><strong>Highlighted area:</strong> ${escapeHtml(highlightedPixels)} pixels where available. This is an AI estimate for the displayed image, not a diagnosis.</p>
      <h2>Conclusion &amp; recommendations</h2>
      <div class="conclusion"><p>${escapeHtml(conclusionText)}</p><p><strong>Recommendation:</strong> A qualified clinician should review the complete study and make the final clinical decision.</p></div>
      <h2>Figures</h2>
      <div class="figures">
        <figure><img src="${scanImage}" alt="Original scan"><figcaption>Figure 1 — Original ${escapeHtml(organ.display_name)} ${escapeHtml(MODALITY_LABEL[organ.modality] ?? organ.modality)} image.</figcaption></figure>
        <figure><img src="${maskImage}" alt="Segmentation mask"><figcaption>Figure 2 — Segmentation mask generated or supplied as reference.</figcaption></figure>
        <figure><img src="${overlayImage}" alt="Scan with segmentation overlay"><figcaption>Figure 3 — Scan with model overlay. Colored regions indicate areas for review.</figcaption></figure>
      </div>
      <div class="signature"><strong>Clinician review</strong><p>Name: ____________________________________ &nbsp;&nbsp; Date: __________________</p><p>Signature / decision: __________________________________________________________</p></div>
      <footer>This report contains an AI-generated imaging review draft. It is not a diagnosis and must be verified by a qualified clinician in the context of the complete study and patient history.<br>Neuro · Model output: ${escapeHtml(dataset)} · Generated ${escapeHtml(generatedAt)}</footer>
      <script>window.onload = () => { window.focus(); window.print(); }</script>
      </body></html>`)
    reportWindow.document.close()
  }, [demoCase, organ, result, verdict])

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDrag(false)
    onFiles(e.dataTransfer.files)
  }

  const statusText = useMemo(() => {
    if (apiStatus === 'checking') return 'Waking API\u2026 free tier can take a minute'
    if (!health) return 'API still waking\u2026 retrying automatically'
    return organReady
      ? `Ready to check ${organName} scans`
      : `Service is up, but no ${organName} model is trained yet`
  }, [apiStatus, health, organName, organReady])

  return (
    <div className="shell">
      {/* ---------- Hero ---------- */}
      <header className="hero">
        <h1 className="brand">
          Neuro <span className="mark">AI</span>
        </h1>
        <p className="tagline">
          Pick an organ, drop in a scan. We’ll check it for a possible tumor
          and give you a plain-English answer.
        </p>
      </header>

      {/* ---------- Status ---------- */}
      <div className="status-row">
        <span className="pill">
          <span
            className={`dot ${
              apiStatus === 'ready' && organReady
                ? ''
                : apiStatus === 'checking'
                  ? 'warn'
                  : 'bad'
            }`}
          />
          {statusText}
        </span>
        {apiStatus !== 'ready' && (
          <button
            type="button"
            className="btn ghost"
            onClick={() => {
              setApiStatus('checking')
              setHealthTick((n) => n + 1)
            }}
          >
            Retry now
          </button>
        )}
      </div>

      <section className="workspace">
        {/* ---------- Organ picker ---------- */}
        <div className="demo-buttons organ-picker" role="radiogroup" aria-label="Organ to check">
          {organs.map((o) => (
            <button
              type="button"
              role="radio"
              aria-checked={o.key === organ.key}
              key={o.key}
              className={`demo-button${o.key === organ.key ? ' selected' : ''}`}
              onClick={() => {
                if (o.key === organ.key) return
                setOrganKey(o.key)
                setFile(null)
                setResult(null)
                setDemoCase(null)
                setError(null)
              }}
            >
              {o.display_name} · {MODALITY_LABEL[o.modality] ?? o.modality}
            </button>
          ))}
        </div>

        {/* ---------- Upload ---------- */}
        <div
          className={`upload-zone${drag ? ' drag' : ''}`}
          onDragOver={(e) => {
            e.preventDefault()
            setDrag(true)
          }}
          onDragLeave={() => setDrag(false)}
          onDrop={onDrop}
        >
          <input
            type="file"
            accept={organ.upload_formats.join(',')}
            onChange={(e) => onFiles(e.target.files)}
            aria-label={`Upload a ${scanLabel} file`}
          />
          <div className="upload-copy">
            <strong>Drop a {scanLabel} scan here</strong>
            <span>
              {organ.dataset} · {organ.upload_formats.join(', ')}
              {organ.modality === 'CT' ? ' \u00b7 whole NIfTI volumes are scanned slice by slice' : ''}
            </span>
          </div>
        </div>

        {/* ---------- Actions ---------- */}
        <div className="actions">
          <button
            type="button"
            className="btn primary primary-pulse"
            disabled={!file || busy || !organReady}
            onClick={() => void runPredict()}
          >
            {busy
              ? 'Checking the scan\u2026'
              : organ.classes.some((c) => c.finding)
                ? 'Check for a tumor'
                : `Outline the ${organ.classes.map((c) => c.name.toLowerCase()).join(', ')}`}
          </button>
          <button
            type="button"
            className="btn ghost"
            disabled={!file && !result && !demoCase}
            onClick={() => {
              setFile(null)
              setResult(null)
              setDemoCase(null)
              setError(null)
            }}
          >
            Start over
          </button>
          {file ? (
            <span className="file-name">Selected: {file.name}</span>
          ) : null}
          {(result || demoCase) ? (
            <button type="button" className="btn ghost" onClick={printReport}>
              Download PDF report
            </button>
          ) : null}
        </div>

        {/* ---------- Demo picker (reference samples for the selected organ) ---------- */}
        {organDemos.length > 0 ? (
        <section className="demo-picker" aria-labelledby="demo-heading">
          <div className="demo-header">
            <div>
              <h2 id="demo-heading" className="panel-title">Or explore a sample case</h2>
              <p className="demo-caption">
                {organDemos.length} {organDemos[0].source_dataset ?? organ.dataset} reference
                {organDemos.length === 1 ? ' example' : ' examples'}, ready without an API connection.
              </p>
            </div>
          </div>
          <div className="demo-buttons">
            {organDemos.map((sample) => (
              <button
                type="button"
                className={`demo-button${demoCase?.id === sample.id ? ' selected' : ''}`}
                key={sample.id}
                onClick={() => {
                  setDemoCase(sample)
                  setResult(null)
                  setFile(null)
                  setError(null)
                }}
              >
                {sample.title}
              </button>
            ))}
          </div>
        </section>
        ) : null}

        {error ? <p className="error">{error}</p> : null}

        {/* ---------- Results ---------- */}
        {(result || demoCase) && verdict ? (
          <div className="results">
            <div
              className={`verdict ${verdict.found ? 'urgent' : 'clear'}`}
              role="status"
            >
              <p className="verdict-kicker">
                {demoCase
                  ? 'Dataset reference label'
                  : !organ.classes.some((c) => c.finding)
                    ? 'Anatomy outline'
                    : verdict.found
                      ? 'Needs attention'
                      : 'No region marked'}
              </p>
              <h2 className="verdict-title">{verdict.headline}</h2>
              <p className="verdict-detail">{verdict.detail}</p>
              {result ? (
                <p className="provenance">
                  {result.source_format ?? 'BraTS HDF5'} · {result.dataset}.
                  {' '}{result.organism_basis}.
                </p>
              ) : null}
            </div>

            {result ? (
              <div className="metric-row" aria-label="AI review details">
                <div className="metric">
                  <span>Highlighted area</span>
                  <strong>
                    {((tumorPixelCount(result) /
                      (result.image_size[0] * result.image_size[1])) *
                      100).toFixed(1)}%
                  </strong>
                  <small>of this displayed slice</small>
                </div>
                <div className="metric">
                  <span>Review status</span>
                  <strong>{verdict.found ? 'Needs review' : 'No region marked'}</strong>
                  <small>AI estimate, not a diagnosis</small>
                </div>
                {result.metadata?.slice_index ? (
                  <div className="metric">
                    <span>Slice shown</span>
                    <strong>
                      {Number(result.metadata.slice_index) + 1} / {result.metadata.num_slices}
                    </strong>
                    <small>{result.metadata.slice_selection}</small>
                  </div>
                ) : result.metadata && Object.keys(result.metadata).length > 0 ? (
                  <div className="metric">
                    <span>Image source</span>
                    <strong>{result.metadata.modality ?? 'DICOM'}</strong>
                    <small>{result.metadata.series_description ?? 'Research image'}</small>
                  </div>
                ) : null}
              </div>
            ) : null}

            {demoCase ? (
              <div className="case-notes">
                <article>
                  <h3>Where is it?</h3>
                  <p>{demoCase.where}</p>
                </article>
                <article>
                  <h3>The nerdy bit</h3>
                  <p>{demoCase.nerdy}</p>
                </article>
                {demoCase.sample_file ? (
                  <article>
                    <h3>Try it on the model</h3>
                    <p>
                      Download this slice, then drop it in the upload box with{' '}
                      {organ.display_name} selected.
                    </p>
                    <a className="btn ghost" href={demoCase.sample_file} download={demoCase.source}>
                      Download sample slice (.npz)
                    </a>
                  </article>
                ) : null}
              </div>
            ) : null}

            <h2 className="panel-title">What you’re looking at</h2>
            <div className="gallery">
              <figure className="frame">
                <figcaption>The {organName} scan</figcaption>
                <img
                  src={demoCase ? demoCase.images.scan : b64Src(result!.image_png_base64)}
                  alt={`The original ${scanLabel} scan`}
                />
              </figure>
              <figure className="frame">
                <figcaption>
                  {demoCase ? 'Expert reference label' : 'Where it looks odd'}
                </figcaption>
                <img
                  src={demoCase ? demoCase.images.label : b64Src(result!.mask_png_base64)}
                  alt={demoCase ? 'Expert dataset reference label' : 'Areas the AI thinks may be abnormal'}
                />
              </figure>
              <figure className="frame">
                <figcaption>Scan with findings marked</figcaption>
                <img
                  src={demoCase ? demoCase.images.overlay : b64Src(result!.overlay_png_base64)}
                  alt={
                    demoCase
                      ? `${organ.display_name} scan overlaid with the expert reference label`
                      : `${organ.display_name} scan with possible tumor areas highlighted`
                  }
                />
              </figure>
            </div>

            <ul className="legend" aria-label="Color key">
              {organ.classes.map((c) => (
                <li key={c.id}>
                  <span className="swatch" style={{ background: c.color }} />
                  {c.name}
                  {c.finding ? '' : ' (normal organ outline)'}
                </li>
              ))}
            </ul>

            <p className="note">
              {demoCase
                ? `${demoCase.source_dataset ?? 'BraTS 2020'} sample (${demoCase.source}). Colored areas show the expert dataset label, not a model prediction.${demoCase.license ? ` Data: ${demoCase.license}.` : ''} Demo only \u2014 not medical advice.`
                : 'Demo only \u2014 not real medical advice. A clinician would still read the full study. Colored patches = \u201chey, look here,\u201d not a prescription.'}
            </p>
          </div>
        ) : null}
      </section>
    </div>
  )
}
