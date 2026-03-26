---
name: brand-guidelines
description: Applies the Midnight Tech brand colors and typography to frontend artifacts. Use when building UI components, dashboards, forms, or any visual interface that should have a cohesive, high-contrast, dark-mode-first production-ready look-and-feel.
license: MIT
---

# Midnight Tech — Brand Guidelines

## Overview

This skill applies a bold, high-contrast dark-mode-first brand identity to frontend components and interfaces. The aesthetic is inspired by modern developer tooling and data-dense enterprise dashboards — precise, sharp, and visually commanding.

**Keywords**: branding, dark mode, visual identity, styling, brand colors, typography, developer tools, enterprise UI

---

## Brand Colors

### Primary Palette

**Core Colors:**

- **Void Black**: `#080d14` — Primary backgrounds, deep surfaces
- **Carbon**: `#111827` — Card backgrounds, elevated surfaces
- **Graphite**: `#1f2937` — Secondary surfaces, sidebars
- **Ash**: `#374151` — Borders, dividers
- **Mist**: `#9ca3af` — Secondary text, placeholder text
- **Ghost White**: `#f9fafb` — Primary text, headings

### Accent Colors

- **Neon Cyan**: `#06b6d4` — Primary CTAs, active states, highlights
- **Electric Indigo**: `#6366f1` — Links, interactive elements, focus indicators
- **Phosphor Green**: `#22c55e` — Success messages, online status, positive metrics
- **Amber Flare**: `#f97316` — Warnings, degraded status, medium priority
- **Crimson**: `#f43f5e` — Errors, critical alerts, destructive actions
- **Solar Gold**: `#eab308` — Premium features, elevated tiers, featured items

### Semantic Colors

```css
/* Status Indicators */
--status-active: #06b6d4;     /* Cyan */
--status-success: #22c55e;    /* Phosphor Green */
--status-warning: #f97316;    /* Amber Flare */
--status-critical: #f43f5e;   /* Crimson */
--status-premium: #eab308;    /* Solar Gold */
--status-interactive: #6366f1; /* Electric Indigo */
```

---

## Typography

### Font Stack

**Headings**: `'Space Grotesk', Inter, -apple-system, BlinkMacSystemFont, sans-serif`
- Geometric, technical, and highly legible at all sizes
- Weights: 600 (semibold) for section headings, 700 (bold) for page titles

**Body Text**: `Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
- Clean and neutral; optimized for dense information layouts
- Weights: 400 (regular) for body, 500 (medium) for labels and UI text

**Monospace**: `'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace`
- For code blocks, IDs, timestamps, and system-generated values

### Type Scale

```css
--text-xs: 0.6875rem;  /* 11px - Labels, badges, metadata */
--text-sm: 0.8125rem;  /* 13px - Secondary text, captions */
--text-base: 0.9375rem; /* 15px - Body text */
--text-lg: 1.0625rem;  /* 17px - Lead text, subtitles */
--text-xl: 1.25rem;    /* 20px - Card headings */
--text-2xl: 1.5625rem; /* 25px - Section headings */
--text-3xl: 2rem;      /* 32px - Page titles */
```

---

## UI Components

### Buttons

**Primary Button:**
- Background: `#06b6d4` (Neon Cyan)
- Text: `#080d14` (Void Black — high contrast on bright background)
- Hover: `#0891b2` (deeper cyan)
- Border-radius: `4px`
- Padding: `10px 20px`
- Font-weight: `600`
- Letter-spacing: `0.02em`

**Secondary Button:**
- Background: `transparent`
- Border: `1px solid #374151`
- Text: `#f9fafb`
- Hover background: `#1f2937`

**Destructive Button:**
- Background: `transparent`
- Border: `1px solid #f43f5e`
- Text: `#f43f5e`
- Hover background: `rgba(244, 63, 94, 0.08)`

### Cards

- Background: `#111827`
- Border: `1px solid #1f2937`
- Border-radius: `6px`
- Shadow: `0 2px 8px rgba(0, 0, 0, 0.4)`
- Padding: `24px`
- Accent top-border (optional): `2px solid #06b6d4`

### Inputs

- Background: `#0f1623`
- Border: `1px solid #374151`
- Text: `#f9fafb`
- Placeholder: `#4b5563`
- Border-radius: `4px`
- Focus border: `#06b6d4`
- Focus ring: `0 0 0 3px rgba(6, 182, 212, 0.15)`

### Data Tables

- Header background: `#1f2937`
- Header text: `#9ca3af`
- Row background (default): `#111827`
- Row background (alternate): `#0f1623`
- Row hover: `#1a2535`
- Border color: `#1f2937`

---

## Design Principles

### 1. Contrast as Communication
- High contrast between surfaces creates clear visual depth
- Use light accents (cyan, indigo) sparingly to direct attention
- Reserve color for meaning — status, action, priority

### 2. Density Without Clutter
- Information-rich layouts are acceptable; visual noise is not
- Use subtle borders and shadows to separate content regions
- Generous inner padding within cards and panels

### 3. Technical Precision
- Sharp edges (4–6px radii) reflect a tool-first aesthetic
- Monospace elements reinforce data accuracy
- Consistent 8px spacing grid for alignment and rhythm

### 4. Accessibility in Dark Mode
- All text must meet WCAG AA contrast (minimum 4.5:1 for body text)
- Focus indicators must be visible against dark backgrounds
- Never rely on color alone to convey meaning

---

## Application

### When to Apply

Use this skill when:
- Building developer-facing dashboards and admin panels
- Creating data monitoring or analytics interfaces
- Designing system status or operational tooling UIs
- Any internal tool, command palette, or productivity interface
- Dark-themed customer portals or enterprise applications

### How to Apply

1. Always set `background-color: #080d14` or `#111827` as the base surface
2. Use CSS variables for all color references — never hardcode hex values in components
3. Apply `Space Grotesk` for headings and `Inter` for body text (import from Google Fonts)
4. Follow the 8px spacing grid strictly
5. Use `4px`–`6px` border-radius for a precise, tool-like feel
6. Add subtle top-border accents on cards to indicate category or status

---

## Example CSS Variables

```css
:root {
  /* Surfaces */
  --color-bg: #080d14;
  --color-bg-elevated: #111827;
  --color-bg-overlay: #1f2937;
  --color-border: #374151;
  --color-border-subtle: #1f2937;

  /* Text */
  --color-text: #f9fafb;
  --color-text-secondary: #9ca3af;
  --color-text-muted: #4b5563;

  /* Accents */
  --color-primary: #06b6d4;
  --color-primary-hover: #0891b2;
  --color-secondary: #6366f1;
  --color-success: #22c55e;
  --color-warning: #f97316;
  --color-error: #f43f5e;
  --color-premium: #eab308;

  /* Typography */
  --font-heading: 'Space Grotesk', Inter, -apple-system, BlinkMacSystemFont, sans-serif;
  --font-body: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;

  /* Spacing (8px grid) */
  --spacing-1: 0.25rem;
  --spacing-2: 0.5rem;
  --spacing-3: 0.75rem;
  --spacing-4: 1rem;
  --spacing-6: 1.5rem;
  --spacing-8: 2rem;
  --spacing-12: 3rem;

  /* Border Radius */
  --radius-sm: 2px;
  --radius-md: 4px;
  --radius-lg: 6px;
  --radius-xl: 10px;

  /* Shadows */
  --shadow-sm: 0 1px 3px rgba(0, 0, 0, 0.3);
  --shadow-md: 0 4px 12px rgba(0, 0, 0, 0.4);
  --shadow-lg: 0 10px 30px rgba(0, 0, 0, 0.5);
  --shadow-glow-cyan: 0 0 12px rgba(6, 182, 212, 0.25);
  --shadow-glow-indigo: 0 0 12px rgba(99, 102, 241, 0.25);
}
```