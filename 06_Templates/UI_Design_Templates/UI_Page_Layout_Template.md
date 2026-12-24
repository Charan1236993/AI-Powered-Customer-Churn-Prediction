# UI Page Layout Template — `[Page Name]`

> **Template Notice:** Copy once per application screen to document layout structure, navigation placement, states, responsiveness, and API dependencies.

---

## 1. Page Metadata

| Field | Value |
| :--- | :--- |
| **Page Name** | `[Page Name]` |
| **Route Path** | `/[role]/[page-slug]` |
| **Authorized Role(s)** | `[ROLE_1, ROLE_2]` |
| **Layout Shell** | `[Authenticated AppLayout / Public Auth Layout]` |
| **Primary API Endpoint(s)** | `[GET /api/resource, POST /api/resource]` |
| **FRD Requirement Ref(s)** | `[FR-XXX]` |

---

## 2. Purpose & User Goal

`[One to two sentences describing what the user accomplishes on this page and any key constraints (e.g., read-only vs. mutating, decision-support disclaimer).]`

---

## 3. Structural Wireframe (Desktop)

```text
+----------------------------------------------------------------------+
| Sidebar (264px) | Header: [Menu] [Logo] | [Section / Page Title]     |
|                 |                        [Avatar] [Name/Role] [Exit] |
|  [Brand]        +----------------------------------------------------+
|  - Nav item 1   | Page Toolbar: [Subtitle]            [Primary Btn]  |
|  - Nav item 2*  +----------------------------------------------------+
|  - Nav item 3   | [Filters / Notice Banner (optional)]               |
|                 +----------------------------------------------------+
|                 | [KPI Grid / Summary Strip]                         |
|                 +----------------------------------------------------+
|                 | [Primary Content Panel: Form / Table / Cards]      |
|  [Footer Note]  +----------------------------------------------------+
|                 | [Pagination / Secondary Panel (optional)]          |
+----------------------------------------------------------------------+
```

---

## 4. Page Regions & Content

| Region | Components Used | Data Source | Interactive Actions |
| :--- | :--- | :--- | :--- |
| Toolbar | Title, subtitle, primary/refresh buttons | Static / state | `[Refresh / Create / Reset]` |
| Notice / Alert Banner | Status pill, dismissible banner | API / context | `[Dismiss]` |
| Main Content | `[Form / Table / Cards / Chart]` | `[Endpoint field]` | `[Submit / Filter / Sort / Inspect]` |
| Secondary / Footer | Pagination or disclaimer note | API metadata | `[Previous / Next]` |

---

## 5. Required UI States

| State | Visual Representation | User Actions Available |
| :--- | :--- | :--- |
| **Initial / Empty** | `[Empty-state card explaining next step]` | `[Create / Upload / Clear Filters]` |
| **Loading** | `[Spinner card with role="status", disabled submit/refresh]` | `[None — prevent duplicate submits]` |
| **Success / Populated** | `[Data cards/table + optional confirmation banner]` | `[Edit / Inspect / Paginate / Refresh]` |
| **Validation Error** | `[Inline field error linked via aria-describedby]` | `[Correct field & resubmit]` |
| **API / Network Error** | `[role="alert" panel with safe sanitized message]` | `[Retry]` |
| **Unauthorized (`403`)** | `[Access Restricted view]` | `[Return to allowed workspace]` |

---

## 6. Responsive Adaptations

| Viewport | Layout Adjustment |
| :--- | :--- |
| **Desktop (`> 960px`)** | `[Sticky sidebar, 2-column or multi-card grid]` |
| **Tablet (`<= 960px`)** | `[Drawer sidebar, grids collapse to 1 column]` |
| **Mobile (`<= 640px`)** | `[Compact header, stacked toolbar buttons, horizontal table scroll]` |

---

## 7. Security & Accessibility Checklist

- [ ] Route protected by frontend guard **and** backend authorization.
- [ ] No secrets, tokens, password hashes, or unnecessary PII displayed.
- [ ] No direct HTTP library calls inside the page (uses service layer).
- [ ] Loading/error/empty states announce properly via ARIA (`role="status"`, `role="alert"`).
- [ ] Duplicate form submissions prevented while request is in flight.
- [ ] Keyboard navigation (`Tab`, `Enter`, `Escape`) verified.
