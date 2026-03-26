---
name: frontend-design
description: Create distinctive, production-grade frontend interfaces for the Midnight Tech project. Use when building web components, pages, forms, dashboards, or any UI that needs a polished, high-contrast dark-mode aesthetic suited to developer tooling and enterprise data platforms.
license: MIT
---

# Frontend Design — Midnight Tech

This skill guides the creation of distinctive, production-grade frontend interfaces that reflect a modern, dark-mode-first enterprise platform — precise, data-dense, and visually commanding.

---

## Design Philosophy

### Core Principles

1. **Precision Over Decoration** — Every element should serve a clear purpose; ornamental design is avoided in favor of functional clarity
2. **Depth Through Contrast** — Layered dark surfaces create visual hierarchy without relying on shadows or gradients alone
3. **Technical Credibility** — The interface should feel like a tool built for professionals, not a consumer product
4. **Performance-First** — Minimal repaints, hardware-accelerated transitions, no layout jank

---

## Aesthetic Direction

### Recommended Style: "Dark Mode Enterprise"

**Characteristics:**
- Deep, layered surfaces ranging from void-black to graphite
- High-contrast cyan and indigo accents that cut through dark backgrounds
- Sharp geometry with tight border radii (2–6px)
- Monospace elements used deliberately to reinforce data accuracy
- Purposeful, understated motion — nothing decorative

**Avoid:**
- Light or white backgrounds (this is a dark-first system)
- Rounded, friendly shapes that soften the technical aesthetic
- Overuse of accent colors — reserve them strictly for interactive or status elements
- Heavy gradients or glow effects used purely for decoration

---

## Typography

### Font Recommendations

**Primary Choice (Headings):**
```css
font-family: 'Space Grotesk', Inter, -apple-system, BlinkMacSystemFont, sans-serif;
```

**Body Text:**
```css
font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
```

**Monospace (IDs, timestamps, system values, code):**
```css
font-family: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;
```

---

## Color Palette

### Base Colors

| Name        | Hex       | Usage                                  |
|-------------|-----------|----------------------------------------|
| Void Black  | `#080d14` | Page background, deepest surface       |
| Carbon      | `#111827` | Card backgrounds, elevated surfaces    |
| Graphite    | `#1f2937` | Secondary surfaces, sidebars, headers  |
| Ash         | `#374151` | Borders, dividers                      |
| Mist        | `#9ca3af` | Secondary text, placeholder text       |
| Ghost White | `#f9fafb` | Primary text, headings                 |

### Accent Colors

| Name            | Hex       | Usage                                      |
|-----------------|-----------|--------------------------------------------|
| Neon Cyan       | `#06b6d4` | Primary CTAs, active states, highlights    |
| Electric Indigo | `#6366f1` | Links, interactive elements, focus rings   |
| Phosphor Green  | `#22c55e` | Success messages, online status            |
| Amber Flare     | `#f97316` | Warnings, degraded status                  |
| Crimson         | `#f43f5e` | Errors, critical alerts, destructive actions |
| Solar Gold      | `#eab308` | Premium indicators, elevated tier features |

---

## Component Guidelines

### Forms

**Input Fields:**
- Background: `#0f1623`
- Border: `1px solid #374151`
- Text: `#f9fafb`
- Placeholder: `#4b5563`
- Border-radius: `4px`
- Padding: `12px 16px`
- Focus border: `#06b6d4`
- Focus ring: `0 0 0 3px rgba(6, 182, 212, 0.15)`

**Submit Button:**
- Background: `#06b6d4`
- Hover: `#0891b2`
- Text: `#080d14` (dark text on bright background for maximum contrast)
- Font-weight: `600`
- Padding: `12px 28px`
- Border-radius: `4px`
- Transition: `all 0.2s ease`

**Destructive / Secondary Button:**
- Background: `transparent`
- Border: `1px solid #f43f5e`
- Text: `#f43f5e`
- Hover background: `rgba(244, 63, 94, 0.08)`

**Validation States:**
- Error border: `#f43f5e`
- Success border: `#22c55e`
- Error message color: `#f87171`, font-size: `0.8125rem`

### Cards

```css
.card {
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4);
  padding: 24px;
}

/* Optional: category accent via top border */
.card--primary {
  border-top: 2px solid #06b6d4;
}

.card--warning {
  border-top: 2px solid #f97316;
}
```

### Status Badges

```css
.badge {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 4px;
  font-size: 0.6875rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.badge-active     { background: rgba(6, 182, 212, 0.12);  color: #06b6d4; }
.badge-success    { background: rgba(34, 197, 94, 0.12);  color: #22c55e; }
.badge-warning    { background: rgba(249, 115, 22, 0.12); color: #f97316; }
.badge-critical   { background: rgba(244, 63, 94, 0.12);  color: #f43f5e; }
.badge-premium    { background: rgba(234, 179, 8, 0.12);  color: #eab308; }
.badge-secondary  { background: rgba(99, 102, 241, 0.12); color: #6366f1; }
```

### Data Tables

```css
.table th {
  background: #1f2937;
  color: #9ca3af;
  font-size: 0.6875rem;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  padding: 10px 16px;
  border-bottom: 1px solid #374151;
}

.table tr:nth-child(even) { background: #0f1623; }
.table tr:nth-child(odd)  { background: #111827; }
.table tr:hover           { background: #1a2535; }
.table td {
  padding: 12px 16px;
  border-bottom: 1px solid #1f2937;
  color: #f9fafb;
  font-size: 0.875rem;
}
```

---

## Motion & Animation

### Principles

1. **Purposeful** — Animation should communicate state change, not entertain
2. **Tight** — 120–250ms for most transitions; never exceed 400ms
3. **Hardware-accelerated** — Prefer `transform` and `opacity` over layout-triggering properties
4. **Subtle** — Dark interfaces amplify motion; keep movements small

### Key Animations

**Page / Panel Reveal:**
```css
@keyframes fadeInUp {
  from {
    opacity: 0;
    transform: translateY(12px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.panel {
  animation: fadeInUp 0.3s ease-out;
}

.panel-row {
  animation: fadeInUp 0.3s ease-out;
  animation-delay: 60ms;
  animation-fill-mode: both;
}
```

**Button Hover:**
```css
.button {
  transition: background 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
}

.button:hover {
  transform: translateY(-1px);
  box-shadow: 0 0 14px rgba(6, 182, 212, 0.3);
}
```

**Loading / Skeleton State:**
```css
@keyframes shimmer {
  0%   { background-position: -400px 0; }
  100% { background-position: 400px 0; }
}

.skeleton {
  background: linear-gradient(90deg, #1f2937 25%, #374151 50%, #1f2937 75%);
  background-size: 800px 100%;
  animation: shimmer 1.4s infinite linear;
  border-radius: 4px;
}
```

---

## Layout Patterns

### Dashboard / Data Panel Layout

```
┌──────────────────────────────────────────────────┐
│  [Logo]  Midnight Tech       [User] [Settings]   │
├──────────┬───────────────────────────────────────┤
│          │                                        │
│  [Nav]   │   ┌──────────┐  ┌──────────┐         │
│  - Home  │   │  Metric  │  │  Metric  │         │
│  - Data  │   └──────────┘  └──────────┘         │
│  - Logs  │                                        │
│  - Users │   ┌──────────────────────────────┐   │
│          │   │  Data Table / Chart           │   │
│          │   │                               │   │
│          │   └──────────────────────────────┘   │
│          │                                        │
└──────────┴───────────────────────────────────────┘
```

### Form Panel Layout

```
┌──────────────────────────────────────────────┐
│  [Logo]                           [Nav]       │
├──────────────────────────────────────────────┤
│                                              │
│    ┌──────────────────────────────────┐     │
│    │  Panel Title                     │     │
│    │  Subtitle / helper text          │     │
│    ├──────────────────────────────────┤     │
│    │  [Form Fields]                   │     │
│    │  - Input                         │     │
│    │  - Input                         │     │
│    │  - Select / Dropdown             │     │
│    │  - Textarea                      │     │
│    │  - Status indicator              │     │
│    │                                  │     │
│    │  [Primary Button]                │     │
│    └──────────────────────────────────┘     │
│                                              │
└──────────────────────────────────────────────┘
```

### Responsive Breakpoints

```css
/* Mobile first */
.container {
  padding: 16px;
  background: #080d14;
  min-height: 100vh;
}

/* Tablet */
@media (min-width: 768px) {
  .container {
    padding: 32px;
    max-width: 680px;
    margin: 0 auto;
  }
}

/* Desktop */
@media (min-width: 1024px) {
  .container {
    max-width: 780px;
  }
}
```

---

## Accessibility

### Requirements

All interfaces must meet WCAG AA standards. Dark mode does not exempt from contrast requirements — in some cases it demands more care, particularly with muted secondary text against dark surfaces.

- **Contrast**: Body text (`#f9fafb` on `#111827`) and secondary text (`#9ca3af`) must maintain a minimum 4.5:1 ratio
- **Focus indicators**: All interactive elements must have a visible focus ring (cyan ring preferred: `0 0 0 3px rgba(6, 182, 212, 0.4)`)
- **Labels**: All form inputs must have associated `<label>` elements; visually hidden labels are acceptable with `sr-only`
- **Error messages**: Must be associated via `aria-describedby` and use `role="alert"` for screen reader announcement
- **Loading states**: Must be communicated via `aria-live` or `aria-busy` attributes

### Example

```jsx
<label htmlFor="identifier" className="sr-only">
  Identifier
</label>
<input
  id="identifier"
  type="text"
  aria-required="true"
  aria-invalid={hasError}
  aria-describedby={hasError ? "identifier-error" : undefined}
  className="input-dark"
/>
{hasError && (
  <p id="identifier-error" role="alert" className="text-error text-sm">
    Please enter a valid identifier.
  </p>
)}
```

---

## Implementation Checklist

For any interface built under the Midnight Tech design system:

- [ ] `Space Grotesk` loaded for headings; `Inter` for body text
- [ ] Base background set to `#080d14`; elevated surfaces use `#111827` or `#1f2937`
- [ ] All accent colors applied via CSS variables, not hardcoded hex values
- [ ] Form inputs styled with dark backgrounds and cyan focus rings
- [ ] Status badges use translucent tinted backgrounds (not solid fills)
- [ ] Data tables use alternating row backgrounds with subtle hover states
- [ ] All interactive elements have visible focus indicators
- [ ] Skeleton shimmer used for loading states (not spinners)
- [ ] Animations use `transform`/`opacity` only; transitions ≤ 250ms
- [ ] Responsive layout implemented mobile-first
- [ ] WCAG AA contrast verified on all text and interactive elements
- [ ] Error and success states are communicated visually and via ARIA

---

## Inspiration References

**Look to these for aesthetic direction:**
- Vercel's dark dashboard
- PlanetScale's console UI
- Linear's dark mode interface
- GitHub's dark theme

**Key takeaway:** Precise, fast, trustworthy. The interface should feel like a well-engineered tool — not a marketing page.