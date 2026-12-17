# UI guidelines: a real, store-quality app (not AI-looking)

Applies to the Flutter app (Phase 8) and the look of the web dashboard (Phase 7).
Project-specific part first, then the fixed rules.

## About the project

- App name: **Galactik Football**
- What it does and for whom: upload or record a football match (5-a-side or full pitch) and get
  back an annotated video, a tactical map, team and player stats and a match report. For
  amateur players, small teams and coaches.
- Brand feeling: a professional sports-analytics app: confident, clean, numbers first.
- Brand colours: pitch green `#16C784` (brand), whistle amber `#FFB020` (highlight), team
  blue `#4DA3FF` / team pink `#FF5D8F` (same as the annotated video). Dark background
  `#0D1311`, light background `#F4F6F3`.
- Font: IBM Plex Sans Arabic (professional, analytical, clear digits in both scripts).
- Signature: 20 px cards with a hairline border and a green-tinted two-layer shadow, a faint
  pitch-line motif on key cards, pill buttons, floating bottom nav with a raised centre button.
- Languages: Arabic RTL (default) + English.
- Main screens: home / matches, upload, processing progress, match results (videos, team
  stats, player cards, report).

## Goal

Design a UI that looks like a real app downloaded from the store and built with a budget: not a
template, not default Material/Cupertino, not a "graduation project". Every screen should look
like a screenshot from the app's App Store page.

Before writing code, write a short design direction message: feeling, colours (light and
dark), font, and the shape of cards, buttons and navigation. It must come from the app's idea
and brand feeling, not the same look every time.

## 1) Design system first, screens second

- A ThemeExtension (e.g. `AppTokens`) reached via `context.tokens` holding every colour:
  background, surfaces (3 levels), borders (2), text (4 levels), brand, accent, a highlight
  colour for offers or alerts, ok/error, card colour, sheet colour, navigation bar colour.
- No colour or number written directly inside widgets. Everything comes from the tokens.
- Text, borders and surfaces are derived from the text / brand colour with opacity
  (e.g. 3% / 6% / 10%), not random greys. That keeps colours consistent.
- Fixed scales: spacing on a 4 scale (4, 8, 12, 16, 20, 24, 32), a limited radius set
  (small / medium / large / pill) and a limited set of text sizes.
- Build the shared components in `core/widgets` before any screen: card, button variants,
  chips, fields, icon button, section title, bottom sheet, empty and error states. All screens
  are built from them only.

## 2) What makes it look real

- Subtle depth: two-layer shadows (thin close line + soft, large, far, transparent shadow,
  tinted with the brand colour, not black), hairline borders, stacked surfaces with close
  tones. No heavy Material shadow.
- A background with life: not a flat colour. A soft gradient or glow in brand colours, or a
  simple texture, depending on the brand feeling.
- Clear hierarchy: a large title with medium weight and slightly negative letter-spacing;
  everything else calmer. Only one thing is the most important on each screen (one clear
  primary button).
- Buttons and cards with personality: one distinctive shape repeated across the app (pill,
  specific corners, gradient or tinted shadow), not default Material buttons.
- Considered navigation: a designed bottom nav (floating or distinctive); the main feature gets
  a prominent spot. Hidden while the keyboard is open; no content hidden behind it.
- Real images and content: high-quality images (Unsplash or brand images) and realistic names,
  numbers and prices. No "Lorem ipsum", "Product 1", "Test", and no "demo" wording in the UI.
- Small details: badges, counters, icons in lightly tinted squares, thin dividers, and correctly
  formatted numbers (currency, separators, relative dates).

## 3) Light and dark

- Both designed, not one inverted. Dark uses a dark background with the brand's soul (not pure
  #000), semi-transparent surfaces, and accent colours slightly brighter so they stand out.
- Readable contrast in both (primary text, secondary text, text on buttons).

## 4) Font and language

- A google_fonts family that supports Arabic and English and fits the brand
  (e.g. IBM Plex Sans Arabic, Cairo, Tajawal, Readex Pro, Noto Kufi Arabic), with a reason.
- All strings in ARB files. No hardcoded text.
- RTL everywhere: `EdgeInsetsDirectional`, `AlignmentDirectional`, directional icons flip.
- Western digits in the UI even in Arabic, unless the project asks otherwise.

## 5) Every screen has 4 states

- Loading: a skeleton shaped like the content, not a lone spinner.
- Empty: a simple illustration drawn in code with brand colours + title + one line of
  explanation + a button to a useful next step.
- Error: an understandable message in the user's language (not an exception message) +
  "try again".
- Success / content: the normal view.
- Snackbars floating and rounded, auto-dismissed.

## 6) Motion

- Splash with the logo and a short animation (~2–3 s); the native splash uses the same
  background colour so there is no white flash.
- `Hero` for images from lists to details, smooth page transitions.
- Tap feedback (slight scale or a tuned ripple); state changes animate instead of jumping.
- 200–350 ms and `easeOutCubic` mostly. Motion serves, not decoration.

## 7) Quality rules (before saying "done")

- `flutter analyze` clean and the app builds.
- No overflow on a small phone (360 px) or a large one; nothing under the notch or the nav bar.
- Try every screen: Arabic and English × light and dark, on a real phone.
- Touch targets at least 44 px; readable contrast.
- No logic inside widgets: Widgets → Providers → Repositories.
- At the end, screenshot the key screens in light and dark to review the look together.
