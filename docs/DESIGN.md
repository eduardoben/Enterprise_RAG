# Design System: EnterRAG Web Interface

> Note: Frontend UI/UX specification (originally drafted under the working title *HectisAI Landing Page*) guiding the styling, typography, color tokens, and motion rules of [`frontend/`](../frontend/).

## 1. Visual Theme & Atmosphere
A restrained, gallery-airy interface with confident asymmetric layouts and fluid spring-physics motion. The atmosphere is clinical yet warm — like a well-lit architecture studio. It emphasizes high-agency, clarity, and deliberate spatial zoning without clutter or AI clichés.

## 2. Color Palette & Roles
Colors are managed via CSS variables and must support both Light and Dark modes. Direct hex codes are banned outside of the root theme block.

### Light Mode
- **Canvas White** (`#F8FAFC`) — Primary background surface.
- **Pure Surface** (`#FFFFFF`) — Card and container fill.
- **Charcoal Ink** (`#0F172A`) — Primary text, depth, and strong structural boundaries.
- **Muted Steel** (`#64748B`) — Secondary text, descriptions, and metadata.
- **Whisper Border** (`rgb(226 232 240 / 50%)`) — Card borders, 1px structural lines.
- **Cerulean Accent** (`#0284C7`) — Single accent for CTAs, active states, and focus rings.

### Dark Mode
- **Canvas Slate** (`#0F172A`) — Primary background surface (inverted from Light Canvas).
- **Elevated Slate** (`#1E293B`) — Card and container fill.
- **Ice White** (`#F8FAFC`) — Primary text, high contrast.
- **Muted Slate** (`#94A3B8`) — Secondary text, descriptions.
- **Ghost Border** (`rgb(255 255 255 / 10%)`) — Subtle separators and card outlines.
- **Cerulean Accent** (`#0284C7`) — Remains identical to preserve brand identity.

## 3. Theme Architecture
- **State Management:** Theme selection must respect OS-level configurations via `window.matchMedia('(prefers-color-scheme: dark)')` on first load.
- **Overrides:** The user must have a manual toggle (Sun/Moon icon) available in the global Navbar. Manual overrides must be persisted to `localStorage`.
- **Implementation:** Dark Mode is applied by adding a `.dark` class to the `<html>` root element. CSS variables inside `:root.dark` within `@layer base` handle color inversions.

## 4. Typography Rules
- **Display:** `Satoshi` — Track-tight, controlled scale, weight-driven hierarchy. No massive sizes just for impact.
- **Body:** `Satoshi` — Relaxed leading (line-height: 1.6), 65ch max-width, neutral secondary color.
- **Mono:** `JetBrains Mono` — For data metrics, code, metadata, timestamps, and high-density numbers.
- **Banned:** `Inter`, `Times New Roman`, `Georgia`, `Garamond`. No generic system fonts or serifs in dashboards.

## 5. Component Stylings
- **Buttons:** Flat, no outer glow. Tactile -1px translate on active (push feedback). Accent fill for primary, ghost/outline for secondary.
- **Cards:** Generously rounded corners (1.5rem to 2rem). Diffused whisper shadow tinted to the background hue. Used only when elevation serves hierarchy. For high-density layouts, replace cards with border-top dividers.
- **Inputs/Forms:** Label above input, helper text optional, error text below. Standard gap spacing. Focus ring in Cerulean Accent. No floating labels.
- **Loaders:** Skeletal loaders matching layout dimensions. No generic circular spinners.
- **Empty States:** Composed, illustrated compositions indicating how to populate data — not just "No data" text.

## 6. Layout Principles
- **Spatial Separation:** No overlapping elements — every element occupies its own clean spatial zone. No absolute-positioned content stacking.
- **Asymmetric Structure:** Centered Hero sections are BANNED. Force Split Screen, Left-Aligned, or Asymmetric Whitespace.
- **Grid Architecture:** Use CSS Grid over Flexbox math. Never use `calc()` percentage hacks. No "3 equal cards horizontally" layouts — use 2-column Zig-Zag, asymmetric grid, or horizontal scroll.
- **Containment:** Contain layouts using max-width constraints (e.g., 1400px centered). Full-height sections must use `min-h-[100dvh]`.
- **Responsive (Mobile-First):** All multi-column layouts collapse to single column below 768px. No horizontal scroll on mobile. Headlines scale via `clamp()`. Interactive elements minimum `44px` tap target. Vertical section gaps reduce proportionally (`clamp(3rem, 8vw, 6rem)`).

## 7. Motion & Interaction
- **Spring Physics:** `stiffness: 100, damping: 20` — premium, weighty feel. No linear easing.
- **Perpetual Micro-Interactions:** Every active component should have an infinite loop state (Pulse, Typewriter, Float, Shimmer).
- **Staggered Orchestration:** Never mount lists instantly — use cascade delays for waterfall reveals.
- **Performance:** Animate exclusively via `transform` and `opacity`. Never animate `top`, `left`, `width`, `height`. Grain/noise filters on fixed pseudo-elements only.

## 8. Anti-Patterns (Banned AI Tells)
- **NEVER** use emojis anywhere.
- **NEVER** use the `Inter` font.
- **NEVER** use generic serif fonts (`Times New Roman`, `Georgia`, `Garamond`).
- **NEVER** use pure black (`#000000`).
- **NEVER** use neon/outer glow shadows.
- **NEVER** use oversaturated accents (e.g., generic AI purple/neon gradients).
- **NEVER** use excessive gradient text on large headers.
- **NEVER** use custom mouse cursors.
- **NEVER** overlap elements — clean spatial separation always.
- **NEVER** use 3-column equal card layouts for feature rows.
- **NEVER** use generic names ("John Doe", "Acme", "Nexus").
- **NEVER** use fake round numbers (`99.99%`, `50%`).
- **NEVER** use AI copywriting clichés ("Elevate", "Seamless", "Unleash", "Next-Gen").
- **NEVER** use filler UI text ("Scroll to explore", "Swipe down", scroll arrows, bouncing chevrons).
- **NEVER** use broken Unsplash links — use `picsum.photos` or SVG avatars.
- **NEVER** use centered Hero sections.
