# FIELdPROOF
## Product Requirements Document (PRD)

**Product:** FieldProof  
**Category:** Project Delivery Assurance & Evidence Intelligence  
**Version:** 1.0  
**Status:** Proposed — Hackathon MVP  
**Competition:** Zura Hack 2026  
**Target market:** Development funders, NGOs, project assurance firms and public-sector oversight organisations.

**Product positioning:** Prove what was promised. Verify what was delivered.

---

# 1. Executive Summary

FieldProof is an evidence-driven project delivery assurance platform that connects project commitments, procurement records, financial information, physical implementation evidence and post-completion outcomes.

It addresses a persistent challenge in public and development-funded projects: the difficulty of establishing whether reported project progress corresponds with actual implementation and whether completed projects deliver their intended outcomes.

Existing solutions provide project tracking, procurement transparency, field data collection and monitoring. However, these capabilities are distributed across different systems and workflows.

FieldProof aims to provide a unified evidence layer through which authorised organisations can:

- Establish a structured identity for every project.
- Connect approved scope, contracts and financial milestones.
- Collect geographically and temporally contextualised field evidence.
- Compare reported progress against independently submitted evidence.
- Identify inconsistencies across project records.
- Generate traceable, evidence-backed assurance reports.
- Monitor projects beyond reported completion.

The platform will support human-led verification. AI will assist with evidence extraction, comparison and discrepancy detection, but will not independently declare corruption or fraud.

---

# 2. Problem Statement

## 2.1 Background

Government-funded and development projects frequently involve multiple stakeholders, including funding institutions, implementing agencies, contractors, monitoring organisations and beneficiaries.

Information about these projects is distributed across procurement records, budget documents, payment records, contractor reports, inspection reports, photographs and beneficiary feedback.

This creates challenges when organisations attempt to establish whether:

1. An approved project was actually initiated.
2. The contracted work corresponds with the approved project scope.
3. Financial disbursements correspond with implementation progress.
4. Reported milestones are supported by independent evidence.
5. Physical outputs meet the required specifications.
6. Completed projects are handed over and used by their intended beneficiaries.

Research from Tracka, ICPC and Nigeria's Auditor-General documents non-execution, abandonment, irregular payments, substandard delivery and completed but unused infrastructure.

## 2.2 Formal Problem Statement

Development funders and project oversight organisations lack a consistently connected and independently auditable evidence environment for reconciling project commitments, financial transactions, reported milestones, physical implementation and post-completion outcomes.

Consequently, establishing whether funded projects have been delivered according to their approved scope, financial commitments, timelines and intended outcomes requires fragmented information gathering and verification processes.

**How might we create a unified project-delivery assurance system that connects these different sources of evidence and helps organisations identify, investigate and document discrepancies throughout a project's lifecycle?**

## 2.3 Problem Validation

The following research findings inform the product:

| Evidence | Finding |
|---|---|
| Tracka 2024/2025 | 2,760 projects monitored across 28 states, with documented non-execution, abandonment and fraudulent delivery |
| ICPC CEPTI Phase VI | 1,721 projects tracked, with findings involving substandard delivery, abandoned projects and unused completed infrastructure |
| Auditor-General 2024 | Findings involving payments for unexecuted or improperly executed work |
| NOCOPO | Existing procurement transparency infrastructure with documented data-quality limitations |
| World Bank GEMS | Established need for geo-enabled field monitoring and supervision |

These findings establish the underlying problem. They do not establish that every organisation experiences the same workflow deficiencies or that no competing product addresses them.

---

# 3. Product Vision

To become a trusted evidence infrastructure for establishing whether funded projects deliver what they promise.

## 3.1 Product Mission

Make project delivery independently verifiable, financially traceable and continuously auditable.

## 3.2 Product Principles

1. **Evidence before conclusions:** Every material finding must reference supporting evidence.
2. **Human accountability:** AI recommendations must remain reviewable by authorised humans.
3. **Traceability:** Every submission, modification and verification decision must be attributable.
4. **Independent verification:** Contractor-reported progress must be distinguishable from independently verified progress.
5. **Data integrity:** Evidence must retain its original context and provenance.
6. **Interoperability:** FieldProof should complement existing systems rather than unnecessarily replace them.

---

# 4. Target Users and Personas

## 4.1 Primary Customers

### A. Development funders

Organisations financing infrastructure and community development projects.

Their needs:
- Verify that funded milestones have been achieved.
- Understand discrepancies between payments and progress.
- Access consolidated project evidence.
- Assess delivery risks across their portfolios.

### B. Third-party monitoring organisations

Independent organisations responsible for monitoring project implementation.

Their needs:
- Collect field evidence.
- Coordinate inspections.
- Compare contractor reports against observations.
- Prepare evidence-backed monitoring reports.

### C. NGOs and implementing partners

Organisations responsible for executing donor-funded projects.

Their needs:
- Maintain project records.
- Submit milestone evidence.
- Track implementation.
- Respond to verification requests.
- Maintain auditable reporting histories.

## 4.2 User Personas

| Persona | Role | Main objective |
|---|---|---|
| Portfolio Manager | Funder | Monitor several funded projects |
| Field Officer | Monitoring organisation | Submit physical verification evidence |
| Project Manager | Implementing NGO | Report milestones and progress |
| Independent Verifier | Assurance organisation | Validate submitted evidence |
| Beneficiary | Community member | Report project outcomes and problems |
| Administrator | Organisation | Manage users, access and audit records |

---

# 5. Product Scope

FieldProof will operate around five core capabilities.

1. Project identity and lifecycle management.
2. Financial and procurement reconciliation.
3. Field evidence collection and verification.
4. AI-assisted discrepancy investigation.
5. Evidence-backed assurance reporting.

## 5.1 Project Lifecycle

FieldProof must recognise the following lifecycle:

1. Project proposal and approval.
2. Procurement and contract award.
3. Implementation initiation.
4. Milestone execution.
5. Physical verification.
6. Financial reconciliation.
7. Completion and handover.
8. Post-completion utilisation and outcome monitoring.

A project must not automatically be marked successful simply because its reported construction work is complete.

---

# 6. Functional Requirements

## FR-01: Organisation and User Management

The system shall support multiple organisations operating within the platform.

Requirements:

- Organisation registration.
- User invitations.
- Organisation-level access control.
- Role-based permissions.
- Project-level access restrictions.
- User activity history.

Roles:

| Role | Permissions |
|---|---|
| Organisation Admin | Manage organisation and users |
| Portfolio Manager | Create and oversee projects |
| Project Manager | Manage project information and submit reports |
| Field Officer | Submit field evidence |
| Independent Verifier | Review and verify evidence |
| Viewer | Read authorised project records |

A contractor must not be able to independently approve their own submitted evidence.

## FR-02: Project Registration

Users with appropriate permissions shall be able to create projects.

Required fields:

- Project name.
- Unique project reference.
- Project description.
- Project category.
- Funding organisation.
- Implementing organisation.
- Contractor, where applicable.
- Approved budget.
- Contract value.
- Project location.
- Planned start date.
- Expected completion date.
- Approved scope.
- Project objectives.
- Expected beneficiaries.

The platform shall assign every project a unique identifier.

### Project identity

The platform must distinguish between projects with similar names.

A project identity shall combine:

- Unique project ID.
- Funding reference.
- Implementing organisation.
- Location.
- Contract reference.
- Project scope.

This is necessary to avoid incorrectly associating evidence with another project.

## FR-03: Milestone Management

Users shall be able to define project milestones.

Each milestone shall contain:

- Milestone name.
- Description.
- Expected completion date.
- Completion criteria.
- Associated project scope.
- Expected deliverables.
- Reported completion percentage.
- Required supporting evidence.

Example:

Project: Construction of a rural healthcare centre.

Milestones:

1. Site preparation.
2. Foundation construction.
3. Structural completion.
4. Roofing and external works.
5. Electrical and plumbing installation.
6. Equipment installation.
7. Inspection and handover.

The system shall preserve the distinction between reported completion and independently verified completion.

## FR-04: Financial and Procurement Records

The platform shall support the recording and importation of financial and procurement information.

Supported inputs:

- Approved budgets.
- Contract award documents.
- Payment records.
- Disbursement schedules.
- Variation orders.
- Invoices.
- Completion certificates.

Import methods:

- Manual entry.
- CSV upload.
- Excel upload.
- Document upload.
- Future external system integrations.

The platform shall associate financial records with their corresponding projects and milestones.

### Reconciliation requirements

The system shall calculate:

- Approved budget versus contract value.
- Contract value versus recorded disbursements.
- Disbursements versus reported progress.
- Disbursements versus verified progress.
- Original contract value versus approved variations.

The system must not assume that financial disbursement percentage should always equal physical completion percentage.

It must support milestone-based payment schedules and different contract structures.

## FR-05: Field Evidence Collection

Field officers shall be able to submit project evidence.

Supported evidence:

- Photographs.
- Videos.
- Text observations.
- GPS coordinates.
- Submission timestamp.
- Inspection notes.
- Project milestone reference.
- Optional beneficiary feedback.

Each evidence submission shall contain:

- Unique evidence ID.
- Project ID.
- Milestone ID.
- Submitter ID.
- Submission timestamp.
- Recorded location.
- Media references.
- Description.
- Verification status.

### Evidence provenance

The system shall distinguish between:

- Original uploaded media.
- Extracted metadata.
- User-entered information.
- AI-generated observations.
- Human verification decisions.

The original evidence must remain available for authorised reviewers.

The system shall not treat GPS metadata, device timestamps or photographs as conclusive proof that an event occurred as reported.

These are evidence signals that require corroboration.

## FR-06: Evidence Verification

Authorised verifiers shall be able to examine submitted evidence.

Verification checks shall include:

1. Whether evidence belongs to the selected project.
2. Whether the submitted location corresponds with the project location.
3. Whether evidence supports the claimed milestone.
4. Whether evidence conflicts with previous submissions.
5. Whether the evidence is sufficiently clear for assessment.
6. Whether additional physical inspection is necessary.

Possible statuses:

- Submitted.
- Under review.
- Verified.
- Rejected.
- Requires additional evidence.
- Disputed.

Only authorised human reviewers can issue a final verification decision.

## FR-07: AI-Assisted Evidence Intelligence

AI shall assist reviewers by extracting information and identifying inconsistencies.

### Capabilities

**A. Document intelligence**

Extract relevant information from:

- Contract documents.
- Invoices.
- Project reports.
- Inspection reports.
- Completion certificates.

Extracted information must retain references to the original document and relevant pages or passages.

**B. Evidence comparison**

Compare submitted photographs and descriptions against:

- Previous project submissions.
- Expected milestone deliverables.
- Project specifications.

Identify possible duplicate or visually similar evidence.

Similarity does not establish fraud.

**C. Location intelligence**

Compare reported project locations against approved coordinates and expected geographic boundaries.

Flag substantial inconsistencies for investigation.

**D. Milestone analysis**

Compare contractor-reported progress with available field evidence and project requirements.

Identify unsupported or contradictory completion claims.

**E. Financial reconciliation**

Identify unusual relationships between reported progress, payment events and milestone requirements.

**F. Investigation assistant**

Allow authorised reviewers to ask questions such as:

- What evidence supports the reported completion of this milestone?
- Which financial records relate to this project?
- Are there inconsistencies between reported and independently verified progress?
- Which milestones lack supporting evidence?
- What information is required before this project can be marked verified?

Every answer must reference the underlying records.

The AI must distinguish between verified facts, reported claims, missing information and analytical recommendations.

## FR-08: Discrepancy Management

The system shall create discrepancy records when relevant inconsistencies are identified.

Each discrepancy shall contain:

- Discrepancy ID.
- Associated project.
- Related milestone.
- Description.
- Evidence references.
- Detection method.
- Severity.
- Review status.
- Assigned reviewer.
- Resolution notes.

Possible discrepancy categories:

- Location mismatch.
- Missing milestone evidence.
- Financial inconsistency.
- Reported versus verified progress mismatch.
- Potential duplicate evidence.
- Quality concern.
- Incomplete handover.
- Unconfirmed utilisation.

Severity levels:

- Low.
- Medium.
- High.
- Critical.

Severity must be based on configurable rules and reviewer assessment, not arbitrary AI confidence.

## FR-09: Handover and Utilisation Monitoring

The platform shall support post-completion monitoring.

Requirements:

- Record handover date.
- Record receiving institution or beneficiary.
- Upload handover documentation.
- Record operational status.
- Collect follow-up observations.
- Record maintenance issues.
- Document beneficiary feedback.

Possible statuses:

- Not completed.
- Completed, awaiting handover.
- Handed over.
- Operational.
- Partially operational.
- Non-operational.
- Requires reassessment.

This module distinguishes project completion from actual service delivery.

## FR-10: Assurance Reports

The system shall generate project assurance reports.

Reports shall include:

1. Project overview.
2. Approved scope and budget.
3. Contract information.
4. Financial records.
5. Milestone status.
6. Reported progress.
7. Verified progress.
8. Evidence references.
9. Identified discrepancies.
10. Human verification decisions.
11. Handover status.
12. Utilisation findings.

Export formats:

- PDF.
- CSV for structured records.

Every finding must have traceable supporting evidence.

---

# 7. Core User Journeys

## Journey A: Funder creates a project

1. Funder registers an organisation.
2. Funder creates a project.
3. Funder enters the approved scope and budget.
4. Funder uploads the contract.
5. Funder defines project milestones.
6. Funder assigns an implementing organisation.
7. Project becomes available to authorised stakeholders.

**Expected outcome:** A structured project record exists before implementation begins.

## Journey B: Contractor reports milestone completion

1. Contractor or project manager opens an assigned project.
2. Selects the relevant milestone.
3. Reports completion.
4. Uploads supporting evidence.
5. System records the submission.
6. AI extracts relevant information and performs preliminary checks.
7. Evidence enters the verification queue.

**Expected outcome:** A traceable implementation claim is recorded.

## Journey C: Field officer independently verifies progress

1. Field officer opens the assigned project.
2. Reviews the reported milestone.
3. Visits the project site.
4. Captures photographs and observations.
5. Submits location and inspection information.
6. System associates evidence with the project.
7. Reviewer assesses the evidence.
8. Verification decision is recorded.

**Expected outcome:** Independent observations can be compared against reported progress.

## Journey D: Funder investigates a discrepancy

1. Funder opens the project dashboard.
2. System identifies a discrepancy between reported and verified progress.
3. Funder opens the discrepancy.
4. Reviews the financial records and field evidence.
5. Uses the investigation assistant to retrieve related records.
6. Assigns an independent reviewer.
7. Reviewer records a resolution or requests further inspection.

**Expected outcome:** An investigation trail is established.

## Journey E: Project handover and utilisation

1. Implementing organisation reports completion.
2. Handover documents are submitted.
3. Authorised reviewer verifies handover.
4. Beneficiary or receiving institution provides feedback.
5. Follow-up inspections establish operational status.
6. Project history is updated.

**Expected outcome:** The project has a post-completion evidence record.

---

# 8. Non-Functional Requirements

## NFR-01: Security

- Secure authentication.
- Role-based access control.
- Organisation-level data isolation.
- Secure document storage.
- Encryption in transit and at rest.
- Audit logging.
- Protection against unauthorised evidence modification.

## NFR-02: Reliability

- Failed uploads must not silently disappear.
- Submission operations should be idempotent.
- Records must retain their original timestamps.
- Verification decisions must be recoverable from the audit history.

## NFR-03: Offline Support

Field officers may work in areas with poor internet connectivity.

The mobile interface should support:

- Offline evidence capture.
- Local draft storage.
- Deferred uploads.
- Synchronisation when connectivity returns.
- Duplicate submission prevention.

Offline synchronisation is a target capability; it must be tested rather than assumed.

## NFR-04: Performance

Initial MVP targets:

- Standard dashboard responses: under 2 seconds at the 95th percentile.
- Standard metadata submission: under 3 seconds, excluding media upload.
- Evidence processing: asynchronous.
- PDF report generation: under 15 seconds for typical test projects.

These are proposed engineering targets, not measured performance claims.

## NFR-05: Scalability

The architecture should support:

- Multiple organisations.
- Multiple projects per organisation.
- Multiple users per project.
- Large evidence collections.
- Asynchronous processing.
- Future external integrations.

## NFR-06: Privacy

- Collect only necessary personal information.
- Protect beneficiary identities.
- Restrict sensitive location data where appropriate.
- Obtain consent for identifiable beneficiary submissions.
- Support retention and deletion policies.
- Comply with applicable Nigerian data protection requirements.

---

# 9. Proposed Technical Architecture

## 9.1 Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js, TypeScript |
| UI | Tailwind CSS, shadcn/ui |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| Geospatial | PostGIS |
| Authentication | Supabase Auth |
| Object storage | Supabase Storage or S3-compatible storage |
| AI | LLM API with structured outputs |
| Document extraction | PyMuPDF, OCR |
| Background processing | Celery or equivalent |
| Maps | OpenStreetMap / MapLibre |
| Deployment | Vercel + Railway or equivalent |

The initial architecture should be modular rather than unnecessarily distributed across microservices.

## 9.2 High-Level Architecture

```text
                  USERS
                    |
                    v
             NEXT.JS FRONTEND
                    |
                    v
               FASTAPI
                    |
        +-----------+-----------+
        |           |           |
        v           v           v
     PROJECT     EVIDENCE    FINANCIAL
     SERVICE     SERVICE     SERVICE
        |           |           |
        +-----------+-----------+
                    |
                    v
              POSTGRESQL
                POSTGIS
                    |
          +---------+---------+
          |                   |
          v                   v
      OBJECT STORAGE     BACKGROUND JOBS
                              |
                              v
                       AI PROCESSING
                              |
                    +---------+---------+
                    |         |         |
                    v         v         v
                 DOCUMENT  LOCATION  DISCREPANCY
                 ANALYSIS  CHECKS    DETECTION
                    |         |         |
                    +---------+---------+
                              |
                              v
                       REVIEW QUEUE
                              |
                              v
                     ASSURANCE REPORTS
```

## 9.3 Core Database Entities

| Entity | Purpose |
|---|---|
| organisations | Registered organisations |
| users | Platform users |
| organisation_members | Organisation membership and roles |
| projects | Main project records |
| project_locations | Project geographic information |
| contracts | Contract and procurement information |
| milestones | Project delivery stages |
| financial_records | Budget, payment and disbursement records |
| evidence | Uploaded evidence metadata |
| evidence_files | Stored document and media references |
| inspections | Independent field inspections |
| discrepancies | Identified inconsistencies |
| verification_decisions | Human verification records |
| beneficiaries | Beneficiary references, subject to privacy controls |
| handovers | Handover and acceptance information |
| utilisation_checks | Post-completion monitoring |
| audit_events | Immutable-history design for important actions |

### Data integrity requirements

- Every record must have an organisation context.
- Projects must have stable unique identifiers.
- Evidence must reference a project and, where applicable, a milestone.
- Financial records must reference their source documents.
- Verification decisions must reference the reviewer.
- Original evidence must not be overwritten when new versions are submitted.
- Audit events must preserve the history of material changes.

---

# 10. Evidence Verification and Risk Logic

FieldProof must not produce a simplistic score and call it proof of fraud.

It should distinguish three concepts.

### A. Evidence completeness

How much of the required evidence has been submitted?

### B. Evidence consistency

Do the available records agree with one another?

### C. Verification confidence

How strongly does independently reviewed evidence support the reported claim?

These are different measurements.

A project can have complete documentation but contradictory evidence. It can also have incomplete documentation without any indication of misconduct.

## Initial discrepancy rules

| Condition | System response |
|---|---|
| Evidence location differs materially from approved location | Flag location discrepancy |
| Same or highly similar image appears in unrelated submissions | Flag possible duplicate evidence |
| Reported completion exceeds verified completion | Flag progress discrepancy |
| Payment record has no corresponding expected supporting milestone | Request financial review |
| Handover certificate missing | Flag incomplete handover documentation |
| Completed project has no follow-up utilisation evidence | Request post-completion verification |

All thresholds must be configurable and reviewed in context.

---

# 11. Hackathon MVP Scope

The hackathon MVP must demonstrate the central product thesis without attempting to implement the entire long-term platform.

## Must Have

| Feature | Priority |
|---|---|
| Organisation and user registration | P0 |
| Project creation | P0 |
| Project location | P0 |
| Milestone creation | P0 |
| Financial record upload | P0 |
| Field evidence submission | P0 |
| GPS and timestamp recording | P0 |
| Evidence verification queue | P0 |
| AI-assisted discrepancy detection | P0 |
| Project assurance dashboard | P0 |
| Evidence-backed PDF report | P0 |
| Audit history | P0 |

## Should Have

- Duplicate-image similarity checks.
- Document extraction.
- Financial-to-milestone comparison.
- Beneficiary feedback.
- Basic handover tracking.

## Out of Scope for MVP

- Direct integration with every Nigerian government financial database.
- Automatic verification of actual bank disbursements.
- Automatic detection of corruption.
- National-scale project ingestion.
- Blockchain infrastructure.
- Predictive contractor fraud scoring.
- Full procurement marketplace.
- Automated government enforcement.
- Complex mobile applications for every stakeholder.

These features may be considered later if validated by customer demand.

---

# 12. MVP Demonstration Scenario

The demonstration should use a realistic fictional project.

**Project:** Construction of a rural primary healthcare centre.

**Approved budget:** ₦100 million.

**Contract value:** ₦95 million.

**Reported implementation progress:** 80%.

**Recorded disbursement:** ₦70 million.

**Independent field observation:** 35% completion.

**Outstanding evidence:**
- Structural inspection report.
- Equipment installation evidence.
- Handover certificate.

### Demonstration sequence

1. Create the project and enter its approved scope.
2. Upload the contract and financial records.
3. Define the project milestones.
4. Submit a contractor progress report claiming 80% completion.
5. Submit independent field evidence showing only 35% completion.
6. Let the platform identify the discrepancy.
7. Open the investigation assistant.
8. Ask it to explain which records contradict one another.
9. Review the evidence and assign an independent verifier.
10. Generate the project assurance report.

**The key demonstration moment:** FieldProof should be able to explain precisely why the reported completion claim is not yet independently supported, and show the underlying evidence.

The scenario is fictional and must be clearly labelled as simulated data during the hackathon presentation.

---

# 13. Product Success Metrics

## MVP metrics

| Metric | Target |
|---|---|
| Project registration | Successfully create a complete project record |
| Evidence traceability | 100% of test evidence linked to a project |
| Evidence attribution | 100% of submissions identify their submitter |
| Discrepancy detection | Detect at least 90% of seeded test discrepancies |
| False positives | Measure and report the rate |
| Report generation | Produce a complete report for a test project |
| Auditability | Reconstruct the history of material test actions |

These are test targets, not claimed real-world performance.

## Long-term product metrics

- Percentage of projects with complete evidence histories.
- Time required to prepare an assurance report.
- Percentage of discrepancies resolved.
- Percentage of milestones independently verified.
- Reduction in manual evidence reconciliation time.
- Percentage of completed projects with verified handover.
- Percentage of projects with documented post-completion utilisation.
- Customer retention and institutional adoption.

---

# 14. Competitive Positioning

FieldProof will operate alongside existing monitoring and procurement platforms.

| Existing solution | Primary strength | FieldProof's intended differentiation |
|---|---|---|
| Tracka | Public project tracking and citizen accountability | Structured financial-to-physical-to-outcome evidence reconciliation |
| NOCOPO | Procurement transparency | Connecting procurement records to independently verified delivery |
| KoboToolbox | Field data collection | Linking collected evidence to project lifecycle and assurance decisions |
| World Bank GEMS | Geo-enabled monitoring | Project-to-payment-to-outcome evidence relationships |
| ActivityInfo | NGO M&E | Independent delivery assurance and discrepancy investigation |
| TolaData | Results and indicator management | Traceable reconciliation of project claims against evidence |

FieldProof must not claim that these competitors lack features without conducting a direct product and workflow evaluation.

---

# 15. Business Model

## Primary model: B2B SaaS

Potential customers:

- International development funders.
- Local NGOs.
- Infrastructure monitoring companies.
- Independent assurance firms.
- Public-sector oversight organisations.

### Revenue streams

1. Annual organisation subscriptions.
2. Portfolio-based pricing.
3. Per-project assurance fees.
4. Enterprise integrations.
5. Custom verification workflow contracts.

Pricing will be established through customer research rather than invented at the hackathon stage.

---

# 16. Defensibility and Long-Term Moat

FieldProof's proposed moat is a longitudinal, independently corroborated project-delivery evidence graph.

Over time, the platform can accumulate structured relationships between:

- Project commitments.
- Contractors.
- Locations.
- Financial events.
- Milestones.
- Physical observations.
- Verification decisions.
- Handover records.
- Utilisation outcomes.

This creates three potential advantages.

**1. Data advantage**

Historical evidence and verified outcomes can improve discrepancy detection and project risk assessment.

**2. Workflow advantage**

Organisations accumulate project histories, verification processes and institutional records within the platform.

**3. Trust advantage**

Consistent evidence provenance and independent verification records can make the platform a trusted part of project assurance workflows.

The moat depends on genuine adoption, high-quality data, institutional participation and appropriate data rights. It will not exist merely because the software has been built.

---

# 17. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Incorrect AI conclusions | Human verification and evidence citations |
| Fabricated GPS information | Treat location as a signal, not conclusive proof |
| Poor-quality field evidence | Submission validation and reviewer feedback |
| Duplicate photographs | Similarity detection with human review |
| Missing financial records | Explicitly label unavailable information |
| Competitor overlap | Focus on evidence reconciliation and lifecycle assurance |
| Institutional resistance | Complement existing workflows and systems |
| Data privacy violations | Access controls, minimisation and retention policies |
| False fraud accusations | Never label a person or contractor fraudulent based on AI flags |
| Limited data access | Support manual and document-based imports |

---

# 18. Product Roadmap

### Phase 1 — Hackathon MVP

- Core project management.
- Milestone tracking.
- Evidence collection.
- Financial record association.
- AI-assisted discrepancy investigation.
- Verification workflow.
- Assurance reports.

### Phase 2 — Pilot

- Real NGO or funder pilot.
- Offline evidence capture.
- External procurement data imports.
- More robust document extraction.
- Beneficiary feedback.
- Post-completion monitoring.

### Phase 3 — Institutional Platform

- Portfolio-wide risk intelligence.
- More financial system integrations.
- Advanced geospatial verification.
- Historical project benchmarking.
- Multi-country support.
- Institutional APIs.

---

# 19. Product Acceptance Criteria

The MVP is acceptable when the following workflow works end to end:

- An organisation can register.
- An authorised user can create a project.
- The project can contain approved scope, budget and location.
- Milestones can be created.
- Financial documents and records can be attached.
- A field officer can submit evidence.
- Evidence is attributable and linked to the relevant milestone.
- The system can identify at least one deliberately seeded inconsistency.
- A reviewer can inspect and resolve the discrepancy.
- The platform can generate a report containing the supporting evidence.
- The project history reflects the actions taken.

A visually impressive dashboard without this functioning workflow does not satisfy the MVP.

---

# 20. Final Product Definition

**Product name:** FieldProof

**Tagline:** Prove what was promised. Verify what was delivered.

**Category:** Project Delivery Assurance & Evidence Intelligence.

**Primary customer:** Development funders, third-party monitoring organisations and project assurance teams.

**Core problem:** Fragmented project evidence makes it difficult to reconcile financial commitments, reported implementation, physical delivery and actual outcomes.

**Core solution:** A unified, traceable evidence layer connecting the entire project lifecycle.

**Core differentiation:** Financial-to-physical-to-outcome reconciliation supported by independently corroborated evidence.

**Potential moat:** A longitudinal project evidence graph with verified historical outcomes and institutional workflow integration.

**Product principle:** AI identifies inconsistencies; evidence supports findings; humans make verification decisions.

**Final vision:** A world where funding a project and reporting its completion are not enough. Its delivery must be independently verifiable.

---

*End of PRD — Version 1.0*