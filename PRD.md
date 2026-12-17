Product Requirements Document (PRD): DaraarVec

Product Name: DaraarVec (Cross-Lingual Structural Decay & Collapse Radar)
Tagline: Daraar (दरार/તિરાડ) means "crack" — we find the crack before the collapse.
Event: BharatGen Embeddathon 2026 — Techfest 2026–27, IIT Bombay
Core AI Model: BharatGen Param 2 Embedding (sole AI model permitted)
Primary Case Study: Morbi Suspension Bridge Collapse (Jhulto Pul, October 30, 2022)
Document Version: 2.0 (Revised)
Target Submission: December 17, 2026, 6:00 PM IST

1. Executive Summary

DaraarVec is a zero-LLM, cross-lingual structural forensics and early-warning intelligence layer that sits on top of existing Indian citizen grievance portals (Aaple Sarkar, MyBMC, municipal helplines, CPGRAMS).

Using Param 2 Embedding as its only AI model, DaraarVec ingests raw, vernacular citizen observations in any of India's 22 scheduled languages and English, filters out routine cosmetic noise using Contrastive Margin Scoring, maps vernacular descriptions directly onto formal English structural engineering failure modes, and computes Collapse Drift Velocity — a measure of how fast a physical asset (bridge, building, dam, or hillside) is deteriorating toward catastrophic failure, days or even hours before it happens.

Where this version differs from v1.0: we stop pretending the system is perfect. We show judges the confusion zone where our method struggles, we quantify the precision/recall tradeoff instead of asserting it works, and we translate every chart into a human stake — lives, hours, and a bridge that didn't have to fall.

2. Problem Statement & Real-World Grounding

2.1 The Morbi Tragedy (Forensic Ground Truth)

On October 30, 2022, the 140-year-old Jhulto Pul suspension bridge over the Machchhu River in Morbi, Gujarat collapsed just 4 days after reopening on October 26, killing 135+ people. The Gujarat SIT identified four concrete, observable failure mechanisms:

1. Cable Corrosion & Wire Fracture — 22 of 49 wires in the upstream main cable were already corroded prior to reopening; 27 snapped under load.
2. Improper Suspender Welding — old corroded suspenders were welded directly onto new ones instead of being replaced.
3. Excessive Dead Load — light wooden deck planks were replaced with heavy 4-layered aluminium sheets without a load test.
4. Dynamic Overloading & Resonance — 400–500 people were allowed onto a bridge rated for ~125, causing severe oscillation.

2.2 Why Existing Grievance Systems Fail

• The Vocabulary & Language Chasm — citizens report "rusted wires painted over" in Hindi, "heavy aluminium sheets swaying" in Gujarati, or "creaking welded joints" in Marathi — never "rebar oxidation" or "dynamic deck resonance."
• Isolated Ticket Silos — 10 warnings about the same bridge in 4 languages are logged as 10 unrelated token numbers instead of 1 escalating structural emergency.
• No Severity Separation — fatal structural warnings sit in the exact same 21-day queue as peeling paint and broken streetlights.

2.3 Why This Is a Hard Problem, Not a Keyword Problem

Keyword matching cannot connect "দেয়ালে ফাটল" (Bengali), "deewar mein crack" (Hinglish), and "wall has a fracture" (English) — they share no tokens. They share a direction in embedding space. That direction is the actual product.

3. Target Users & Deployment Model

A read-only intelligence sidecar — zero changes to legacy government portals, zero citizen retraining.

User Persona	Role	Primary Need
Municipal Nodal Officer	Manages Aaple Sarkar / MyBMC ticket queues	Instantly separate life-threatening structural alerts from 90%+ routine maintenance noise.
PWD / Structural Engineer	Inspects bridges, flyovers, public buildings	Receive formal engineering failure classifications backed by linked multilingual citizen evidence.
District Disaster Management (DDMA)	Emergency response & preventive closure	Track real-time Collapse Drift Velocity to order load-testing or closures before failure.

4. Hackathon Constraints & Compliance

• Single AI Model: Param 2 Embedding is the only AI model called anywhere in the product.
• Zero Prohibited Models: No LLMs, no secondary embedding models, no neural re-rankers, no ML-based language detectors (script identification uses deterministic Unicode range checks).
• Zero Generative Text: All UI explanations, alerts, and evidence cards are constructed from retrieved original citizen text, formal engineering anchor labels, and mathematical scores — nothing is generated.
• Full API Transparency: Every call to Param 2 Embedding is logged, counted, and documented in README.md.

5. Core Technical Architecture & Algorithms

5.1 Offline Anchor Indexing (Pre-Computed Once)

Six canonical anchor sets, embedded once via Param 2 Embedding, stored as normalized unit vectors in anchors.npy:

ID	Category	Type	Canonical English Engineering Description
F1	Cable Corrosion & Fracture	Failure	Main suspension cable rust, frayed steel wires, oxidation, snapping strands, unreplaced load-bearing cables.
F2	Joint & Suspender Fatigue	Failure	Improper welding of old and new suspenders, loose bolts, creaking metal joints, sheared rivets.
F3	Excessive Dead Load	Failure	Heavy metal or aluminium deck sheets replacing light timber, sagging span, unverified structural load.
F4	Overloading & Resonance	Failure	Severe overcrowding beyond capacity, violent swaying, rhythmic oscillation, uncontrolled pedestrian load.
F5	Foundation & Pier Scour	Failure	Eroding riverbank soil, exposed bridge pillar base, concrete spalling, widening foundation cracks.
N0	Routine / Cosmetic Noise	Hard Negative	Peeling paint, dirty walkway, ticket queue, broken streetlights, parking issues, garbage near entrance.

5.2 Online Inference Pipeline (Per Incoming Report)

1. Deterministic Script Tagging — identify script (Gujarati, Devanagari, Latin/Hinglish, etc.) via Unicode ranges (0 AI calls).
2. Vectorization — call Param 2 Embedding to obtain unit-normalized vector $\vec{x}$.
3. Contrastive Margin Scoring (Noise Rejection):

$$M(\vec{x}) = \max_{i \in \{1..5\}} \cos(\vec{x}, \vec{f}_i) - \lambda \cdot \cos(\vec{x}, \vec{n}_0)$$

• $\lambda \in [0.85, 1.0]$, calibrated on the validation set.
• $M(\vec{x}) \le \tau_{\text{margin}}$ → Routine / Safe (standard 21-day queue).
• $M(\vec{x}) > \tau_{\text{margin}}$ → Structural Risk, assign $\arg\max_i \cos(\vec{x}, \vec{f}_i)$.

4. Cross-Lingual Deduplication & Clustering — group flagged reports for the same asset_id whose pairwise cosine similarity exceeds $0.78$, collapsing multilingual duplicates into one Structural Incident Cluster.
5. Collapse Drift Velocity (Core Innovation):

$$\vec{d}_{\text{collapse}} = \frac{\overline{\vec{f}}_{\text{failure}} - \vec{n}_0}{\Vert{}\overline{\vec{f}}_{\text{failure}} - \vec{n}_0\Vert{}}$$

Project each timestamped report $\vec{x}_t$ onto $\vec{d}_{\text{collapse}}$ to get scalar Structural Stress $s(t) = \vec{x}_t \cdot \vec{d}_{\text{collapse}}$. Compute rolling linear regression slope $\frac{ds}{dt}$ over the active time window.

• GREEN (Routine): $s(t) < 0.35$
• AMBER (Inspection Required): $0.35 \le s(t) < 0.65$
• RED (Critical Collapse Risk): $s(t) \ge 0.65$ OR $\frac{ds}{dt} > \theta_{\text{velocity}}$ with $\ge 2$ distinct failure modes active.

5.3 Known Failure Modes of the Method (New)

A mature system names its own blind spots instead of hiding them:

Risk	Why It Happens	Mitigation Shown in Demo
False negative on novel defects	A failure mode with no textual precedent (e.g., a new material defect never described before) has no nearby anchor vector.	Explicit scope note in UI: "DaraarVec augments, does not replace, periodic physical inspection."
False positive on emotionally intense but non-structural complaints	Citizens describing fear or anger ("this bridge is going to kill someone") score close to failure anchors on tone alone.	Margin scoring against N0 dampens this; Confusion Zone chart (6.2) shows residual overlap honestly.
Threshold sensitivity	\tau_{\text{margin}} and \lambda trade precision against recall.	Precision/recall table at 3 candidate thresholds, shown in Module 2 (6.4).

6. Functional Requirements (MVP Scope)

Module 1: Morbi 96-Hour Forensic Replay (Hero View)

• Interactive Timeline Scrubber — Oct 26, 2022 (Reopening) → Oct 30, 2022 (Collapse).
• Live Collapse Drift Chart — time-series plot of Structural Stress $s(t)$ and Drift Velocity, climbing Green → Amber → Red 24+ hours before the actual collapse.
• Active Failure Mode Radar/Bars — real-time breakdown of triggered SIT failure modes (F1–F5).
• Evidence Bridge — the exact original Gujarati, Hindi, Marathi, Hinglish, and English citizen reports that triggered the alert, with Token IDs and cosine margin scores.
• Counterfactual Save Banner (New): a single persistent line above the chart —
"Had DaraarVec been live: RED alert fires Oct 28, 14:20 IST — 48 hours before collapse. Estimated closure window before the Oct 30 disaster: 2 days."
This is the one sentence judges will remember. It converts a cosine similarity score into a human stake.

Module 2: Live Multilingual Citizen Report Simulator

• Free-text input box — any of the 22 Indian languages or English.
• One-click presets, now split into three tiers instead of one:
• Clear Failure — e.g., "cable wires visibly rusted and two have snapped."
• Clear Noise (Hard-Negative Trap) — "the new paint on the bridge is peeling and the ticket queue is too long."
• Adversarial Near-Miss (New) — deliberately ambiguous reports designed to sit close to $\tau_{\text{margin}}$:
• "the bridge feels warmer underfoot than it used to" (early resonance/metal-fatigue signal, easy to dismiss as weather)
• "fewer people are using the river shortcut lately" (informal community risk signal, no engineering vocabulary at all)
• Displays live Contrastive Margin score, matched Engineering Failure Mode, and injects the point directly onto the Drift Chart.

Module 3: Batch CSV Grievance Triage (Portal Sidecar Demo)

This is the actual deployable product — design energy goes here, not just on the Morbi hero view.

• File upload, plus a 1-click sample aaple_sarkar_morbi_export.csv (~80 mixed-language tickets: 60% routine noise, 40% structural warnings).
• Processes the batch, filters routine noise, groups cross-lingual duplicates, outputs a prioritized Structural Triage Queue.
• Triage Queue UI styled as a real nodal-officer dashboard (urgency-sorted rows, asset photos where available, "escalate to PWD" action) — built to look like something a government office would actually click "deploy" on, not just a hackathon demo screen.

Module 4: The Confusion Zone (New)

• A 2D projection (PCA or UMAP over the anchor + report embeddings) showing where routine complaints and genuine structural complaints sit close together in embedding space before margin scoring separates them.
• This is the single most convincing visual for a technical judging panel: it proves the problem is hard, and proves the margin-scoring step is doing real work — not solving a toy problem.

Module 5: Precision/Recall Transparency Panel (New)

• Small fixed table/slider showing classification outcomes at $\tau_{\text{margin}} \in \{0.15, 0.25, 0.35\}$ against the labeled validation set, with precision, recall, and false-negative examples named explicitly.
• Signals to judges that the team understands the statistical honesty expected of an embedding-based classifier, not just its headline accuracy.

Module 6: API Transparency Badge

• Persistent UI indicator: Sole AI Model: BharatGen Param 2 Embedding • Zero LLMs • Session API Calls: N.

7. Data Schema & API Specification

7.1 Grievance Record Schema (CSV / JSON)

{
  "token_id": "MH-2022-88412",
  "timestamp": "2022-10-28T14:20:00+05:30",
  "asset_id": "MORBI_JHULTO_PUL",
  "ward_or_location": "Machchhu Riverfront, Morbi",
  "raw_text": "पुलाचे जॉईंट्स वेल्डिंग केलेल्या जागी हलत आहेत आणि विचित्र आवाज येतोय",
  "declared_department": "Municipal Maintenance"
}

7.2 Classification Output Schema (New)

{
  "token_id": "MH-2022-88412",
  "classification": "Structural Risk",
  "failure_mode": "F2",
  "margin_score": 0.41,
  "cluster_id": "MORBI_JHULTO_PUL_CLUSTER_07",
  "structural_stress_s_t": 0.58,
  "alert_level": "AMBER"
}

8. Judging-Criteria Alignment (New)

Likely Judging Axis	How This PRD Addresses It
Correct, sole use of Param 2 Embedding	Section 4, 5.1, 5.2 — explicit, logged, documented.
Technical depth / originality	Collapse Drift Velocity (5.2.5) and the Confusion Zone visualization (Module 4) go beyond basic similarity search.
Honesty about limitations	Section 5.3, Module 5 — explicit failure modes and precision/recall tradeoffs.
Real-world deployability	Module 3's sidecar framing — zero portal changes, zero citizen retraining.
Emotional/narrative impact	Counterfactual Save Banner, Morbi forensic replay.

9. Explicit Scope Limitations (New)

Stated plainly, not buried:

• DaraarVec cannot detect structural failure modes with no textual precedent in citizen language (e.g., a genuinely novel material defect). It is a triage and prioritization layer, not a replacement for licensed structural inspection.
• Collapse Drift Velocity is only as reliable as the volume and timing density of incoming reports — a bridge with zero citizen complaints before failure (silent structural failure) will not be caught by this system alone.
• Recommended deployment: pair with, not replace, scheduled physical inspection cycles.