# UI Design Plan: Job Operation Board

## Design Brief

**Subject**: Internal operational control board for ops engineers to monitor and edit MongoDB jobs.  
**Audience**: Ops staff on a trusted intranet, power users who stare at this screen daily.  
**Page's single job**: Find a job fast, understand its state, act on it with confidence.  
**Direction**: Comfortable blue — airy and technical, not corporate or dark-mode heavy.

---

## Design Principles

1. **Blue as a material, not a decoration** — blue tints appear in surfaces, focus rings, and interactive states in a system. Not just sprinkled on buttons.
2. **Monospace for data identity** — `job_id` and all ID-class values render in a mono font. The table should feel like a database monitor.
3. **One signature element** — the db-status pulse dot next to the product name. It's functional (ops always wants to know if the backend is alive) and immediately identifies the tool.
4. **Earned density** — ops tools should be dense, but hierarchy must still be readable. `job_id` column is visually primary; all others are supporting.

---

## Color Token System

```
Page wash:        #EEF3FA   (cool periwinkle-tinted, not generic slate-50)
Surface:          #FFFFFF   (white cards and panels)
Surface subtle:   #F5F8FF   (table header, hover rows — barely-there blue)
Overlay:          rgba(15, 23, 42, 0.45)   (drawer backdrop, slightly deeper than current)

Primary:          #2563EB   (blue-600 — CTAs, active tabs, Edit button)
Primary hover:    #1D4ED8   (blue-700)
Primary surface:  #EFF6FF   (blue-50 — table hover rows, focus backgrounds)

Border:           #E2E8F0   (neutral — borders should not be blue-tinted, prevents visual noise)
Border focus:     #93C5FD   (blue-300 — focus rings on inputs)

Text primary:     #111827   (gray-900, slight warm-cool balance vs pure black)
Text secondary:   #374151   (gray-700)
Text muted:       #6B7280   (gray-500)
Text placeholder: #9CA3AF   (gray-400)
Text id:          #1D4ED8   (blue-700 — job_id values in table and drawer)

Status — success: #059669   (emerald-600)
Status — warning: #D97706   (amber-600)
Status — danger:  #DC2626   (red-600)
Status — neutral: #6B7280   (gray-500)
```

**What changed from the current palette:**  
- Page background shifts from `#f8fafc` (cold gray) to `#EEF3FA` (blue-tinted wash)
- Primary action color shifts from `slate-900` (dark gray) to `blue-600`
- Table hover shifts from `slate-50` to `blue-50`
- Focus rings shift from `ring-slate-900/10` to `ring-blue-300/40`

---

## Typography

### Font Stack

**UI text**: `Geist Sans` — geometric sans-serif, designed for dense data UIs, excellent number rendering.  
**Data / IDs**: `Geist Mono` — same family, monospaced. Designed to pair with Geist Sans.

Both available via `@fontsource/geist-sans` and `@fontsource/geist-mono` (no external CDN needed).

```css
/* index.css */
body {
  font-family: 'Geist Sans', ui-sans-serif, system-ui, sans-serif;
}

.font-mono,
.data-id {
  font-family: 'Geist Mono', ui-monospace, 'Cascadia Code', monospace;
}
```

### Type Scale (no changes to px values, only application)

| Role | Current | New |
|---|---|---|
| Product name | `text-sm font-semibold` | `text-base font-semibold font-mono` |
| Table header | `text-xs font-medium text-slate-500` | `text-xs font-medium text-blue-900` on `bg-blue-50` |
| `job_id` values | `text-sm text-slate-700` | `text-sm font-mono text-blue-700` |
| Other cell values | `text-sm text-slate-700` | unchanged |
| Drawer tab | `text-xs font-medium` | unchanged |
| DL key labels | `text-xs font-medium text-slate-400` | `text-xs font-medium text-slate-500` (slightly darker) |

---

## Component Redesigns

### Header

**Current**: `border-b border-slate-200 bg-white/90 py-3` — thin, no identity.

**New**:
- Add a `3px` top border in `bg-gradient-to-r from-blue-500 to-blue-400` (the only decorative gradient in the entire design)
- Increase to `py-4`
- Product name in `font-mono` — communicates "technical tool" without needing an icon
- Add **db-status pulse dot** (see Signature Element below)

```
┌──────────────────────────────────────────────────────────────────┐
│ ≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡≡ blue gradient strip (3px) ≡≡≡≡≡≡≡≡≡≡≡≡≡ │
│ Job Operation Board  ●          [search input ______] [field ▾]  │
│                      ↑                                            │
│                  status dot                                       │
└──────────────────────────────────────────────────────────────────┘
```

### Signature Element: DB Status Dot

A small circle (8px) next to the product name.

| State | Color | Animation |
|---|---|---|
| Connecting / loading schema | `bg-blue-400` | slow pulse (`animate-pulse`) |
| Connected / schema loaded | `bg-emerald-500` | none — solid |
| Error / schema failed | `bg-red-500` | none |

This is driven by `schemaQuery` state already available in `App.tsx`. It's functional, not decorative — ops staff always wants to know if the backend is alive.

### Search Bar

Focused state changes from `ring-slate-900/10` to `ring-blue-300/40 border-blue-400`. No other changes to structure.

The field-scope dropdown gets the same focus ring treatment.

### Job Table

**Header row**: `bg-blue-50` with `text-blue-900` — replaces `bg-slate-50 text-slate-500`.  
**Hover rows**: `hover:bg-blue-50` — replaces `hover:bg-slate-50`. Keeps the blue-as-material principle.  
**`job_id` column**: first column cells get `font-mono text-blue-700 font-medium` treatment. All other columns remain normal.

```
┌─────────────────────────────────────────────────────────────────┐
│ job_id (blue-50 bg, blue-900 text) │ field_2   │ field_3       │
├─────────────────────────────────────────────────────────────────┤
│ JOB-001234 (mono, blue-700)        │ value     │ value         │
│ JOB-001235 (mono, blue-700)        │ value     │ value  ← hov  │  ← bg-blue-50 on hover
└─────────────────────────────────────────────────────────────────┘
```

**Loading skeleton**: pulse color changes from `bg-slate-100` to `bg-blue-100/60`.

**Empty state**: icon color changes from `text-slate-300` to `text-blue-200`. Text unchanged.

**Pagination**: 
- Row-count select and page buttons get `focus:border-blue-400 focus:ring-blue-300/40`
- Active page info text: unchanged (stays muted)

### Job Detail Drawer

**Header**: unchanged structure, but `job_id` text uses `font-mono text-blue-700`.  
**Active tab**: `border-blue-600 text-blue-700` replaces `border-slate-900 text-slate-900`.  
**Tab hover**: `hover:text-blue-600` replaces `hover:text-slate-700`.

**Formatted view**:
- "Edit" button: `bg-blue-600 hover:bg-blue-700 text-white` replaces `bg-slate-900`
- DL key labels: `text-slate-500` (slightly darker than current `text-slate-400`)
- Values that are IDs or look like IDs: `font-mono text-blue-700`

**Audit log badges** (changed_keys): Stay as `bg-slate-100 text-slate-600`. These represent field names, not statuses — neutral is correct here.

**Conflict warning**: unchanged (amber is correct for this).

### Edit Form

**Input focus ring**: `ring-blue-300/40 border-blue-400` replaces `ring-slate-900/10`.  
**Save changes button**: `bg-blue-600 hover:bg-blue-700` replaces `bg-slate-900`.  
**Confirm write button**: stays `danger` (red) — the destructive action should stay clearly red.

### Primitives (`ui/primitives.tsx`)

Updated variants:

```typescript
primary: "bg-blue-600 text-white hover:bg-blue-700 active:bg-blue-800",
// focus ring on all buttons:
// focus-visible:ring-blue-500 (replaces ring-slate-900)
```

Input and Select focus: `focus:border-blue-400 focus:ring-2 focus:ring-blue-300/40`

Badge: unchanged — neutral gray is correct for key names.

---

## Tailwind Config Extensions

```javascript
// tailwind.config.js
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Geist Sans", "ui-sans-serif", "system-ui", "sans-serif"],
        mono: ["Geist Mono", "ui-monospace", "Cascadia Code", "monospace"],
      },
      colors: {
        // Page-level surfaces (not in default Tailwind)
        app: "#EEF3FA",
      },
    },
  },
  plugins: [],
};
```

---

## Packages to Add

```bash
# Frontend
npm install @fontsource/geist-sans @fontsource/geist-mono
```

Import in `main.tsx`:
```typescript
import "@fontsource/geist-sans/400.css";
import "@fontsource/geist-sans/500.css";
import "@fontsource/geist-sans/600.css";
import "@fontsource/geist-mono/400.css";
import "@fontsource/geist-mono/500.css";
```

---

## Implementation File Map

| File | Changes |
|---|---|
| `frontend/package.json` | Add `@fontsource/geist-sans`, `@fontsource/geist-mono` |
| `frontend/tailwind.config.js` | Add `fontFamily` + `colors.app` extensions |
| `frontend/src/main.tsx` | Import fontsource CSS |
| `frontend/src/index.css` | Change body bg to `#EEF3FA`; update `color-scheme` |
| `frontend/src/App.tsx` | Page bg `bg-app`; header gradient strip; db-status dot |
| `frontend/src/components/ui/primitives.tsx` | Button primary → blue; Input/Select focus → blue |
| `frontend/src/components/SearchBar.tsx` | Focus ring → blue |
| `frontend/src/components/JobTable.tsx` | Header bg/text; hover row; job_id mono+blue; skeleton color |
| `frontend/src/components/JobDetailDrawer.tsx` | Tab active color; job_id display; Edit button |
| `frontend/src/components/EditJobForm.tsx` | Save button → blue; input focus → blue |

---

## What Stays the Same

- All animations (`slide-in-right`, `fade-in`) — they're already good
- Drawer/overlay structure — works well
- Pagination layout — no structural changes
- All error/warning states (red, amber) — semantic colors are already correct
- Component API surface — zero breaking changes to props or hooks

---

## Design Anti-Checklist (what this plan avoids)

- No dark mode (this is a daytime ops tool on a trusted intranet)
- No zebra striping (adds visual noise in dense tables)
- No rounded avatars or user cards (no auth/user concept)
- No gradient backgrounds on surfaces (only the 3px header strip)
- No border-radius > 8px (`rounded-lg` is already the maximum — keep it)
- No numbered step markers (this is not a sequential process UI)
- No animations beyond the two already present
