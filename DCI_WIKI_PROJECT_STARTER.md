# DCI Project Wiki Starter Document – Technical Expanded Edition

This markdown file serves as the **Claude Code and Azure DevOps Wiki ingestion template** for the DCI Project Wiki.  
It is not meant to be displayed directly in the wiki but rather used by Claude Code to scaffold and enforce structure, formatting, and metadata standards.

---

## Suggested Wiki Structure

This structure ensures logical separation between project, client, and technical documentation.

```
1. Project Overview
   - Project Summary
   - Client Overview
   - Goals & Objectives
   - Success Criteria (KPIs)
   - Stakeholders & Roles

2. Client Background
   - Business Context
   - Market Overview
   - Customer Journey
   - Client Pain Points
   - Strategic Objectives

3. Technical Solution Overview
   - Architecture Overview
   - AI Automation Pipeline
   - Purchase Order Solution
     - Overview
     - Architecture
     - Data Processing
     - Validation Logic
     - Deployment
   - Quoting Agent Solution
     - Overview
     - Architecture
     - LLM Workflow
     - Pricing Logic
     - Integration Points
   - Integration Services
   - Testing and Validation

4. Operations & Governance
   - Runbook
   - Security and Compliance
   - Quality Assurance
   - Data Governance
   - Escalation and Support

5. Future Roadmap
   - Next Phase Development
   - Automation Expansion
   - Scalability Plan
   - AI Model Enhancements
   - Long Term Success Criteria

6. Knowledge Base & Training
   - User Guides
   - Training Recordings
   - FAQs
   - Glossary
```

---

## Technical Solution Overview

The **Technical Solution Overview** section serves as the foundation of the DCI Wiki, providing detailed insight into system architecture, 
code organization, integrations, and development workflows. It ensures that current and future developers can effectively understand, 
maintain, and extend the codebase.

### 1. Architecture Overview
Purpose: Explain how all systems, services, and integrations connect.

Include:
- High-level diagram of Azure services, APIs, and data flow
- System boundaries and scope
- Technology stack table
- Infrastructure summary and scaling model
- Assumptions and dependencies

### 2. Solution Components
Break down each solution into consistent documentation sections.

Example for each major component:
- Overview
- Code Structure
- Core Modules
- External Integrations
- AI Model Usage
- Business Logic Summary
- Validation Rules
- Testing Strategy
- Error Handling
- Logging & Telemetry
- Performance Metrics
- Extensibility Hooks
- Known Issues & TODOs

### 3. Data & Storage Architecture
Include:
- Data sources and sinks
- Schema definitions and table references
- Blob storage folder conventions
- Data validation logic
- Refresh and pipeline schedules

### 4. Integration & API Layer
Include:
- External system integrations (e.g., DriveWorks)
- API specifications (endpoints, authentication, error codes)
- Event-driven workflows (e.g., blob triggers)
- Configuration management and environment variables
- Mock/test environments for local validation

### 5. AI & Model Management
Include:
- Prompt engineering templates
- Context retrieval and grounding methods
- Model lifecycle management and retraining
- Performance tracking and accuracy metrics
- Ethical and compliance notes

### 6. Deployment & DevOps
Include:
- CI/CD pipeline overview (build/test/deploy stages)
- Branching and versioning strategy
- Environment configuration (dev/test/prod)
- Rollback and disaster recovery plans
- Infrastructure as Code templates
- Release management and tagging

### 7. Security & Compliance
Include:
- Authentication and authorization model (Azure AD, RBAC)
- Secrets management (Key Vault, environment variables)
- Data encryption (in-transit and at-rest)
- Compliance frameworks and audit logging

### 8. Testing & Quality Assurance
Include:
- Test plan and coverage overview
- Automated and manual validation procedures
- Linting and markdown validation
- Test data management
- Quality thresholds for releases

### 9. Known Issues, Limitations, and Future Enhancements
Include:
- Technical debt tracker
- Model or feature limitations
- Future codebase enhancements
- Links to related ADO backlog items

### 10. Developer Onboarding Guide
Critical for new contributors:
- Prerequisites (tools, permissions)
- Local setup instructions
- How to run/test locally
- Troubleshooting steps
- Points of contact by service or component

---

## Recommended Folder Structure

```
/03_Technical_Solution/
│
├── 00_Architecture_Overview.md
├── 01_Purchase_Order_Solution/
│   ├── Overview.md
│   ├── Architecture.md
│   ├── Validation_Logic.md
│   ├── Data_Processing.md
│   └── Deployment.md
├── 02_Quoting_Agent_Solution/
│   ├── Overview.md
│   ├── Architecture.md
│   ├── LLM_Workflow.md
│   ├── Pricing_Logic.md
│   └── Integration_Points.md
├── 03_Data_Architecture.md
├── 04_Integration_APIs.md
├── 05_AI_Model_Management.md
├── 06_Deployment_and_CICD.md
├── 07_Security_and_Compliance.md
├── 08_Testing_and_Validation.md
└── 09_Developer_Onboarding.md
```

---

## Notes for Claude Code

- This markdown file should be **read as an instruction manual** rather than a rendered page.
- Each section and heading can be used as a seed for automatic page generation.
- Use consistent YAML headers on all generated pages.
- Enforce formatting standards from `CLAUDE.md`.
- Maintain placeholder sections where detailed documentation will be added manually.

---

## Example YAML Header

```yaml
---
title: "Architecture Overview"
owner: "Crowe AI Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["architecture", "technical", "overview"]
---
```

---

## Integration with CLAUDE.md

This markdown document is to be used **alongside the CLAUDE.md file** in the repository root.  
CLAUDE.md defines:
- Formatting and metadata rules
- Page hierarchy conventions
- Validation requirements before merge

This ensures all generated and manually written wiki pages adhere to a consistent documentation standard.

---

## Setup & Validation Integration

This repository includes an automated validation step to keep all wiki content consistent and high-quality. 
Follow these steps to enable it for local authoring, Claude Code sessions, and CI:

### 1) Repository Structure
```
/CLAUDE.md
/DCI_Project_Wiki_Starter_Template_for_Claude.md
/scripts/
  dci_wiki_validator.py
/03_Technical_Solution/
/04_Operations_and_Governance/
/05_Future_Roadmap/
```

### 2) Local/Claude Code Usage
After Claude creates or edits any markdown page, run:
```bash
python scripts/dci_wiki_validator.py --scope auto
```
- For technical pages only: `--scope technical`
- For business overview pages only: `--scope business`

Claude must not commit or open a PR until validation passes (score ≥ 8.0).

### 3) Azure DevOps Pipeline Integration
Add a validation step to the PR pipeline:
```yaml
- script: python scripts/dci_wiki_validator.py --scope auto
  displayName: Validate Wiki Content (DCI)
```

### 4) Authoring Guidelines (enforced by the validator)
- Include YAML frontmatter on every page: `title`, `owner`, `last_updated`, `classification`
- Technical pages must include sections: Purpose, Context, Implementation, Dependencies, Testing, Maintenance
- Include at least one code/config block and reference a diagram image where relevant
- Prefer `code_reference` metadata and performance metrics for technical pages
- Keep a professional tone and avoid vague phrasing

## Technical Page Authoring Policy

All technical pages (under `/03_Technical_Solution/` and its subfolders) must initially contain only a **TODO disclaimer** and a **list of guiding questions/topics**.  
Claude Code or other AI tools **must not invent or populate** these sections with fabricated technical information.

### Example Template

```markdown
---
title: "Page Title"
owner: "TBD"
last_updated: "TBD"
classification: "Internal - Confidential"
status: "Draft"
---

# [Page Title]

> **⚠️ DISCLAIMER: This page is currently a TODO.**
> Content for this section will be developed by the DCI technical delivery team.
> The following are prompts and questions to guide completion.

## Topics & Questions for this Section
- What is the purpose of this component?
- What technical or business problem does it solve?
- What are the main architectural elements?
- Which technologies and frameworks are used?
- What integrations or dependencies exist (internal or external)?
- What configuration parameters or environment variables are required?
- How is data flow managed (input, transformation, output)?
- What are the key validation rules or edge cases?
- What testing or QA processes are in place?
- What are the known limitations or future enhancements planned?
- Who is the primary maintainer or technical owner?

---
```

### Purpose
This ensures that:
- The wiki scaffolding remains consistent across sections
- No fabricated or AI-invented content enters the repository
- Future authors can easily identify where human input is required

