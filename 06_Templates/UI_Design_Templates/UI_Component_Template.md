# UI Component Specification Template — `[ComponentName]`

> **Template Notice:** Copy once per reusable component to document its API contract, visual variants, states, accessibility behavior, and testing expectations.

---

## 1. Component Overview

| Field | Value |
| :--- | :--- |
| **Component Name** | `[ComponentName]` |
| **File Path** | `[src/components/common/ComponentName.tsx]` |
| **Stylesheet Path** | `[src/components/common/ComponentName.css]` |
| **Category** | `[Layout / Navigation / Form / Feedback / Data Display / Overlay]` |
| **Used By** | `[PageA, PageB]` |

**Purpose:** `[Concise description of the single responsibility of this component.]`

---

## 2. Props Interface

```tsx
export interface ComponentNameProps {
  /** [Brief description of required prop] */
  title: string
  /** [Brief description of optional prop and default] */
  variant?: 'default' | 'success' | 'warning' | 'error'
  /** [Callback signature] */
  onAction?: () => void
  /** [Disable interactive elements during pending operations] */
  disabled?: boolean
}
```

| Prop | Type | Required? | Default | Description |
| :--- | :--- | :---: | :--- | :--- |
| `title` | `string` | Yes | — | `[Display title]` |
| `variant` | `'default' \| 'success' \| 'warning' \| 'error'` | No | `'default'` | `[Visual tone]` |
| `onAction` | `() => void` | No | `undefined` | `[Action handler]` |
| `disabled` | `boolean` | No | `false` | `[Disables interaction]` |

---

## 3. Variants & States

| Variant / State | Visual Appearance | Behavioral Notes |
| :--- | :--- | :--- |
| **Default** | `[Surface, border, text tokens]` | `[Normal interactive state]` |
| **Hover / Focus** | `[Hover fill, :focus-visible ring]` | `[Clear keyboard indicator]` |
| **Loading** | `[Spinner / busy label, aria-busy="true"]` | `[Blocks duplicate triggers]` |
| **Disabled** | `[Muted colors, cursor: not-allowed]` | `[Ignores click/keyboard trigger]` |
| **Error** | `[Error tokens, role="alert"]` | `[Shows safe sanitized message]` |
| **Empty** | `[Placeholder copy / guidance]` | `[Optional reset/retry CTA]` |

---

## 4. Layout & Responsive Behavior

- **Desktop:** `[Alignment, min/max width, grid/flex rules]`
- **Mobile (`<= 640px`):** `[Stacking, touch target >= 40px, text wrapping/truncation]`

---

## 5. Accessibility Checklist

- [ ] Uses semantic HTML elements (`<button>`, `<nav>`, `<table>`, `<label>`, `<dialog>`/`role="alertdialog"`).
- [ ] All non-decorative icons/SVGs have `aria-hidden="true"`; icon-only buttons have `aria-label`.
- [ ] Keyboard operable (`Tab`, `Enter`, `Space`, and `Escape` for overlays/drawers).
- [ ] Respects `@media (prefers-reduced-motion: reduce)`.
- [ ] Maintains WCAG 2.1 AA contrast across all states.

---

## 6. Security & Data-Handling Rules

- Does **not** perform direct HTTP/Axios calls (receives data/callbacks via props).
- Does **not** log sensitive props or write PII/tokens to browser storage.
- Renders dynamic text safely via standard framework escaping (no raw HTML injection).

---

## 7. Usage Example

```tsx
<ComponentName
  title="[Example Title]"
  variant="default"
  onAction={() => {
    // [handle action]
  }}
/>
```

---

## 8. Test Cases

| Case | Expected Result |
| :--- | :--- |
| Renders with required props | `[Displays title & default styles]` |
| Disabled / loading state | `[Click handler not invoked]` |
| Error variant | `[Announced via role="alert"]` |
| Keyboard interaction | `[Focus ring visible; Escape closes if overlay]` |
