# UI Design System Template — `[Project Name]`

> **Template Notice:** Copy and populate with your project's actual CSS variables, typography, spacing, breakpoints, and accessibility standards. Avoid embedding unlicensed logos or private assets.

---

## 1. Brand & Visual Identity

- **Product Name:** `[Product Name]`
- **Visual Tone:** `[e.g., Enterprise analytics / Clean minimal / Neutral high-contrast]`
- **Logo Placeholder:** `[path/to/logo.svg]` — document light-background and dark-background variants, minimum height (`[28px desktop / 22px mobile]`), and aspect-ratio rule (`width: auto; object-fit: contain;`).
- **Color Mode:** `[Light only / Light & Dark]`

---

## 2. Color Tokens

### 2.1 Core Surfaces & Text

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--color-surface-page` | `[#f3f6fb]` | App page canvas background |
| `--color-surface-card` | `[#ffffff]` | Cards, panels, modals, header |
| `--color-border` | `[#dce3ee]` | Default hairline borders & dividers |
| `--color-border-strong` | `[#c2ccdc]` | Form inputs & interactive control borders |
| `--color-text-primary` | `[#0f172a]` | Headings & primary body copy |
| `--color-text-secondary` | `[#475569]` | Labels, subtitles, metadata |
| `--color-primary` | `[#1d4ed8]` | Primary buttons, active links, focus border |
| `--color-primary-hover` | `[#1e40af]` | Hover state for primary actions |
| `--color-focus-ring` | `[rgba(29, 78, 216, 0.22)]` | Keyboard focus ring |

### 2.2 Semantic Status Palette

| Status | Background | Text | Border | Usage |
| :--- | :--- | :--- | :--- | :--- |
| **Success / Positive** | `[#ecfdf5]` | `[#065f46]` | `[#a7f3d0]` | Active, completed, low-risk states |
| **Warning / Pending** | `[#fffbeb]` | `[#92400e]` | `[#fde68a]` | Partial success, medium-risk, pending approvals |
| **Error / Danger** | `[#fef2f2]` | `[#991b1b]` | `[#fecaca]` | Failed, high-risk, destructive actions |
| **Info / Selected** | `[#eff6ff]` | `[#1d4ed8]` | `[#bfdbfe]` | Highlighted / selected items, primary role badge |
| **Neutral / Inactive** | `[#f1f5f9]` | `[#475569]` | `[#cbd5e1]` | Disabled, inactive, secondary metadata |

---

## 3. Typography

| Role | Font Family / Size / Weight | Line Height | Usage |
| :--- | :--- | :---: | :--- |
| Base / Body | `[system-ui, sans-serif / 16px / 400]` | `1.5` | Paragraphs & tables |
| Page Title (`h1`) | `[1.2rem–1.5rem / 700]` | `1.2` | Header & hero titles |
| Section Heading (`h2`) | `[1.05rem–1.25rem / 700]` | `1.3` | Card/panel titles |
| Label / Meta | `[0.78rem–0.88rem / 600]` | `1.35` | Form labels, KPI labels, badges |
| Monospace / Code | `[ui-monospace, Consolas, monospace / 0.82rem]` | `1.45` | IDs, hashes, scores, routes |

---

## 4. Spacing, Borders & Elevation

- **Spacing scale:** `[4px, 8px, 12px, 16px, 20px, 24px, 28px, 32px]`
- **Border radius:** Inputs/buttons `[8px]`, cards/modals `[12px–14px]`, pills/avatars `[999px]`.
- **Elevation / shadow:**
  - Card subtle: `0 1px 2px rgba(15, 23, 42, 0.04)`
  - Modal / drawer: `0 20px 44px rgba(15, 23, 42, 0.25)`

---

## 5. Responsive Breakpoints

| Breakpoint | Behavior |
| :--- | :--- |
| `> 960px` | Desktop: persistent sidebar + multi-column grids |
| `<= 960px` | Tablet: collapsible drawer sidebar, 2-column grids stack to 1 |
| `<= 720px` | Mobile landscape: forms & split rows stack vertically |
| `<= 640px` | Mobile portrait: compact header, tight card padding, hidden secondary meta |
| `<= 480px` | Narrow mobile: full-width actions, reduced heading scale |

---

## 6. Motion & Reduced Motion

- Keep micro-transitions short (`0.14s–0.2s ease`).
- Wrap animations/transitions in `@media (prefers-reduced-motion: reduce)`.

---

## 7. Accessibility Standards

- **Contrast:** Meet WCAG 2.1 AA (`>= 4.5:1` normal text, `>= 3:1` large text/UI components).
- **Keyboard navigation:** All interactive controls focusable with visible `:focus-visible` ring; modals/drawers dismissible with `Escape`; include a "Skip to main content" link.
- **ARIA:** Use `role="status"` / `aria-live="polite"` for loading & success updates, `role="alert"` for errors, `role="alertdialog"` for confirmations, `aria-invalid` + `aria-describedby` for form errors, and meaningful `alt` text on informative images.
- **Tables:** Wrap wide tables in horizontal scroll containers (`overflow-x: auto`).

---

## 8. Naming & CSS Conventions

- Scope class prefixes by feature/domain (e.g., `.app-*` shell, `.auth-*` auth, `.card-*` / `.table-*` shared, `.feature-*` pages).
- Prefer reusable CSS custom properties over hardcoded hex values.
