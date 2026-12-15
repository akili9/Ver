# PRICY – Pricing Document for Neuro

**Product:** Neuro – a per‑scan software layer that accelerates and standardises MRI interpretation for radiology and neuro‑oncology teams.

**Positioning:** Neuro does **not** sell brain‑tumor surgery. It sells earlier, more consistent preparation for the decisions that lead to it. The price is a small, recurring software fee positioned alongside a KES 700 k–1 000 k+ clinical episode.

---

## Pricing ladder

| Plan | Target customer | Suggested price | What is included |
|------|-----------------|----------------|------------------|
| **Pilot** | One Nairobi hospital or imaging centre | **Free** *or* KES 50 000–150 000 for 60‑90 days | Limited number of studies, UI access, basic report, feedback channel |
| **Per‑study** | Imaging centres, teleradiology, low‑volume hospitals | KES 500–2 000 per brain MRI | Segmentation overlay, tumor‑volume read‑out, downloadable result, audit trail |
| **Department SaaS** | Hospital radiology / neuro‑oncology unit | KES 300 000–800 000 per site per year | PACS/RIS integration, unlimited or tiered study volume, user accounts, standard support, software updates |
| **Enterprise / network** | Hospital group, county network, insurer | Custom annual contract | Multi‑site deployment (on‑prem or private cloud), SLA, model monitoring, training & onboarding |

---

## Rationale

* **Low‑cost per‑study fee (KES 500‑2 000)** aligns with the “per‑study” pricing used by other radiology‑AI vendors and lets hospitals pay only for the scans they process.
* **Annual department subscription (KES 300 k‑800 k)** offers predictable budgeting for facilities with regular MRI throughput and mirrors the site‑subscription models common in the industry (≈ $10 k‑$100 k / yr).
* **Pilot option** removes early‑adoption risk; centres can test the value (time saved, consistency) before committing to a paid tier.
* **Enterprise tier** captures health‑system or insurer‑level deals, providing a path to higher‑volume contracts as adoption spreads.

---

## Value case to sell to buyers

> **If a hospital performs 100 brain MRIs each month and Neuro saves a radiologist 5 minutes per relevant study, that equals ≈ 8 clinician‑hours saved per month. Beginning surgical or radiation planning just one day earlier can avoid a downstream episode costing KES 700 k–1 000 k+.**

Highlight these outcomes, not AI accuracy alone:

* **Turnaround time** – minutes or hours saved from scan arrival to reviewed result.
* **Radiologist productivity** – reduction in manual contouring or measurement time.
* **Consistency** – reproducible tumor‑region measurement across readers and time points.
* **Prioritisation** – flag studies needing urgent neurosurgical or oncology review.
* **Treatment planning** – volumetric trends and structured overlays for tumor‑board discussion.
* **Data readiness** – exportable masks and measurements for research, registry, or radiotherapy planning (subject to governance).

---

## What Neuro cannot claim (boundaries)

* The current system is a **2D U‑Net trained on BraTS 2020 slices** – a strong research‑to‑demo foundation, **not** a clinical diagnostic product.
* BraTS represents pre‑operative glioma MRI with T1, T1ce, T2, and FLAIR sequences; it does **not** cover every brain‑tumor type, scanner, protocol, or Kenyan patient population.
* Models trained only on BraTS can perform much worse on real clinical data (median Dice 0.81 on BraTS vs 0.49 on clinical data) due to scanner/protocol differences and missing sequences.
* A 64×64, CPU‑friendly 2D model may be fine for a demo, but clinical brain‑MRI segmentation normally requires careful 3D handling, robust preprocessing, quality‑control, uncertainty display, and external validation.
* The product must be clearly labeled **decision support**; a radiologist or neurosurgeon retains final responsibility. FDA‑cleared brain‑tumor contouring tools are explicitly framed as assisting—not replacing—trained professionals.
* In many jurisdictions, clinical segmentation/diagnostic‑support software is regulated as a medical device; deployment requires validation, safety monitoring, and often regulatory clearance or local approval.

---

## Go‑to‑market recommendation

1. **Target** a Nairobi private imaging centre or hospital radiology department with high MRI volume.
2. **Initial use case:** pre‑processing and first‑pass segmentation for **known or suspected glioma MRI**, with radiologist confirmation.
3. **Pilot metric:** median time from MRI completion to radiologist sign‑off; contouring time; inter‑reader variation; percentage of studies flagged for urgent review.
4. **Pricing:** free pilot, then KES 500–1 500 per study or a KES 300 000–800 000 annual site subscription.
5. **Expansion:** add follow‑up scan comparison, tumor‑volume tracking, DICOM/PACS integration, and eventually radiotherapy‑contour export.

The strongest positioning is: **“Neuro does not sell brain-tumor surgery. It sells earlier, more consistent preparation for the decisions that lead to it.”** This places Neuro alongside a KES 700 k–1 000 k+ clinical episode while charging a modest, recurring software fee that a radiology department can justify easily.

---
*Document generated on 24 Nov 2026.*