# Reusable Documentation & UI Design Templates

This folder provides clean, project-agnostic **Markdown templates** for documenting software requirements, technical architecture, and UI design systems.

---

## Folder Contents

| File | Purpose |
| :--- | :--- |
| `FRD_Template.md` | Reusable Functional Requirements Document (FRD) template covering roles, functional requirements, workflows, validation, RBAC, NFRs, acceptance criteria, and traceability. |
| `TDD_Template.md` | Reusable Technical Design Document (TDD) template covering architecture, stack, database design, auth/RBAC, API contracts, frontend design, security, testing, and deployment. |
| `UI_Design_Templates/UI_Design_System_Template.md` | Reusable template for color tokens, typography, spacing, elevations, breakpoints, status palettes, and accessibility rules. |
| `UI_Design_Templates/UI_Page_Layout_Template.md` | Reusable template for documenting application shell layouts, page regions, responsive behavior, wireframes, states, and role access. |
| `UI_Design_Templates/UI_Component_Template.md` | Reusable template for documenting component props, variants, states, accessibility contracts, responsive behavior, and usage guidelines. |

---

## Reusable Templates vs. Project-Specific Documents

| Type | Contains | Location Example |
| :--- | :--- | :--- |
| **Reusable Templates** | Generic section headings, tables, checklists, and `[Placeholder]` fields safe to copy into any project. | `06_Templates/` |
| **Project-Specific Documents** | Actual requirements, implemented endpoints, schemas, benchmarks, and decisions for **this** system. | `02_FRD/Customer_Churn_Prediction_FRD.md`, `03_Technical_Design/Customer_Churn_Prediction_TDD.md`, `04_Testing/Requirements_Traceability_Matrix.md` |

---

## How to Use These Templates

1. **Copy** the desired template into your project's documentation folder (never overwrite the original template in `06_Templates/`).
2. **Rename** the copy using your project naming convention, e.g., `<ProjectName>_FRD_V1.0.md`.
3. **Replace** every `[Placeholder]` with verified project facts.
4. **Mark** unapproved rules or thresholds explicitly as `Pending Business Approval` rather than guessing.
5. **Remove** unused optional rows/sections only after confirming they are out of scope.
6. **Sanitize** before publishing to a public repository: exclude real names, emails, credentials, tokens, local user paths, customer data, and unlicensed branding assets.

---

## Recommended Documentation Workflow

```text
1. Business Requirements (BRD)      -> Define problem, objectives, scope, & business rules
2. Functional Requirements (FRD)    -> Copy FRD_Template.md; map FR-* to BR-* & roles
3. Technical Design (TDD)           -> Copy TDD_Template.md; specify architecture, DB, API, security
4. UI Design Documentation          -> Copy UI_Design_Templates/*.md; define tokens, pages, components
5. Implementation & Testing         -> Verify behavior against FRD/TDD & update RTM
6. Review & Sign-Off                -> Track open decisions and formal stakeholder approvals
```
