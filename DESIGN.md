---
name: Ọjà
description: One agent that haggles for you, in your language. Soft white cards on a pale field, under a real farm photograph.
colors:
  field: "#f3f5ef"
  surface: "#ffffff"
  surface-2: "#f0f2ec"
  surface-3: "#e6e9e1"
  line: "#e1e5dc"
  line-strong: "#c9cfc3"
  ink: "#10261a"
  ink-mute: "#4a5a50"
  ink-faint: "#5f6d64"
  lime: "#c9f158"
  lime-2: "#b8e23f"
  lime-ink: "#1d3a0c"
  leaf: "#12452b"
  leaf-2: "#195a39"
  alert: "#b3261e"
  alert-soft: "#fbe9e7"
typography:
  display:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "clamp(2.5rem, 4.4vw, 4.1rem)"
    fontWeight: 600
    lineHeight: 1.02
    letterSpacing: "-0.035em"
  display-accent:
    fontFamily: "Noto Serif Display, Georgia, serif"
    fontWeight: 400
    lineHeight: 1.06
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "clamp(2rem, 4vw, 3.1rem)"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "-0.03em"
  figure:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "2.4rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "-0.03em"
    fontFeature: "tnum"
  title:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.625
  label:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 500
    lineHeight: 1.35
rounded:
  bubble: "12px"
  tile: "16px"
  card: "22px"
  panel: "28px"
  pill: "9999px"
spacing:
  gap-sm: "10px"
  gap: "12px"
  gap-md: "16px"
  card-pad: "20px"
  inset: "16px"
  section: "96px"
components:
  button-primary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "10px 20px"
  button-leaf:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.surface}"
    rounded: "{rounded.pill}"
    padding: "10px 16px"
  button-leaf-hover:
    backgroundColor: "{colors.leaf-2}"
  icon-button-lime:
    backgroundColor: "{colors.lime}"
    textColor: "{colors.lime-ink}"
    rounded: "{rounded.pill}"
    size: "44px"
  icon-button-lime-hover:
    backgroundColor: "{colors.lime-2}"
  chip:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "4px 10px"
  chip-alert:
    backgroundColor: "{colors.alert-soft}"
    textColor: "{colors.alert}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "4px 10px"
  tab-chip:
    backgroundColor: "{colors.surface-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.tile}"
    padding: "10px 12px"
  tab-chip-active:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "{spacing.card-pad}"
  buyer-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.card}"
    padding: "{spacing.gap-md}"
  buyer-card-out:
    backgroundColor: "{colors.surface-2}"
  buyer-card-won:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.surface}"
  deal-price:
    backgroundColor: "{colors.leaf}"
    textColor: "{colors.lime}"
    typography: "{typography.figure}"
    rounded: "{rounded.tile}"
    padding: "{spacing.gap-md}"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.bubble}"
    padding: "10px 12px"
---

# Design System: Ọjà

## Overview

**Creative North Star: "Open Field"**

Ọjà is the open field and the clear sky over it: a farmer's market made calm and legible. Soft white cards sit on a pale green-white field; the landing opens on a real photograph of a farmer in his field, and everything after it is daylight, not a dark ops console. The system is light-only (`color-scheme: light`).

Density is moderate and generous at the edges. Rounded white cards carry one idea each, lifted from the field by a soft green-tinted shadow. Ink is a deep green-black, secondary text a grey-green. One bright accent, lime, is spent sparingly: the logo tile, the primary action's tile, and on the board the buyer who is currently ahead. The winner's card goes deep leaf green with a lime price, the single loudest moment the system has.

Headlines pair a tight Noto Sans line with a Noto Serif Display italic second line. Figures are Noto Sans in tabular numerals. Icons are Lucide line icons (1.8 stroke) sitting in soft rounded tiles. Motion is a quiet rise: a new message lifts 4px into its card, a new price clears from a slight blur, and reduced motion removes all of it.

**Key Characteristics:**
- Pale field, white rounded cards, soft green-tinted shadows; light theme only.
- Deep green-black ink; lime is the one accent; leaf green is the winner's colour.
- Sans headline with an italic serif second line.
- Tabular figures for every price, count and clock.
- Frosted glass only over the photograph.
- Original-language text first, English gloss in italic beneath.

## Colors

A daylight palette: green-white surfaces, green-black ink, one lime accent, one deep leaf green, and a red kept for warnings.

### Primary
- **Field Lime** (lime): The one accent. The logo tile, the lime arrow tile on the primary CTA, the active tab's icon tile, the voice and replay play buttons, the final step marker, text selection, and on the board the "Leading" / "Winner" pill and the winner's price. Hover deepens to **Ripe Lime** (lime-2), which also draws the lead card's 2px ring and the ribbon's live dot. Text on lime is always **Lime Shadow** (lime-ink), never ink or white.
- **Leaf Green** (leaf): The winner's colour and the "good" figure colour. The won buyer card, the Deal Sheet price panel, the lead buyer's price and status text, sold prices in the ribbon, the logo's Ọ glyph, the focus outline, and the admin's solid buttons (hover **Leaf Green Lit**, leaf-2).

### Tertiary
- **Guard Red** (alert) on **Guard Blush** (alert-soft): Warnings only. Guard-blocked decisions in the decision tape and admin trace, the Simulated chip, admin error banners, and the admin's destructive controls (cancel, pause, "paused" marker).

### Neutral
- **Pale Field** (field): The page ground under everything.
- **Card White** (surface): Cards, chips, the active tab, primary pill buttons.
- **Soft Field** (surface-2): Inset panels inside cards (the farmer's message, the countdown stub, fact lists), inactive tabs, released buyer cards, Ọjà's own message bubbles.
- **Furrow** (surface-3): The tray behind the embedded board and the "below floor" pill.
- **Hairline** (line) and **Hairline Strong** (line-strong): Dividers, card rules, inbound message bubble borders, input borders, idle dots, scrollbars of panels that scroll inside the page (never the page itself, which keeps the system scrollbar).
- **Field Ink** (ink): All primary text and headings.
- **Field Ink Mute** (ink-mute): Secondary text, labels, captions, the italic gloss.
- **Field Ink Faint** (ink-faint): Speaker names over messages, timestamps, empty prices. Still 5:1 on white; never lighter.

### Named Rules
**The One Lime Rule.** Among buyer cards, lime marks only the leader and the winner. Elsewhere it is spent on the logo tile and the one primary action tile per view; never as a background wash or decorative fill.

**The Leaf Is The Win Rule.** A deal is shown as Leaf Green with a Lime price (the winner's card, the Deal Sheet panel). No other surface goes solid leaf except the admin's commit buttons.

**The Red Means Stop Rule.** Guard Red is for guard blocks, the Simulated label, and admin errors or destructive actions. A price below the floor is not an alarm; it is a grey "below floor" pill on Furrow.

## Typography

**Display Font:** Noto Sans (with system-ui, sans-serif)
**Accent Font:** Noto Serif Display Italic (with Georgia, serif)
**Figures:** Noto Sans with tabular numerals

**Character:** A tight, confident sans for the statement, answered by a soft italic serif line that sounds like the market speaking back. Noto is chosen because it covers every Yorùbá, Igbo and Hausa letter (ẹ ọ ṣ ụ ị ṅ ɓ ɗ ƙ) and the combining tone marks; both faces load the latin-ext subset.

### Hierarchy
- **Display** (600, clamp(2.4rem, 3.3vw, 3.4rem), 1.08, -0.035em): The landing hero headline, white over the photograph; one sentence per line (each held on one line from 768px up), the last word set in the serif italic.
- **Display accent** (Serif Display italic 400, inherits size, 1.06, -0.01em): The second line of every headline, and the board's place line ("in Kaduna"). Also the English gloss under a featured quote (18px).
- **Headline** (600, clamp(2rem, 4vw, 3.1rem), 1.05, -0.03em): Section headings on the landing; the board's lot heading at clamp(1.9rem, 3.2vw, 2.75rem).
- **Figure** (600, 2.4–2.6rem, 1, -0.03em, tabular): Sold prices, the countdown, the Deal Sheet price. Buyer card prices run at clamp(1.6rem, 2.3vw, 2.2rem).
- **Title** (600, 15–17px, -0.01em): Card titles, buyer aliases, tab titles, accordion rows (500).
- **Body** (400, 15–17px, 1.625): Landing paragraphs (max ~30rem); board messages at 13px, 1.375.
- **Label** (500, 12–12.5px): Chip text, field labels, speaker names (11px), metadata lines. Sentence case; no tracking.

### Named Rules
**The Two-Line Headline Rule.** Every headline is a sans statement followed by an italic serif line, the second set as a block. One serif line per headline; serif never appears in body copy except the gloss.

**The Original First Rule.** Text in a farmer's or buyer's language is shown first, tagged with its `lang`; the English gloss sits beneath it in italic, muted and smaller. English glosses never replace or precede the original.

**The Tabular Rule.** Every price, count, percentage and clock uses tabular numerals with -0.01em tracking, so figures do not jump as they change.

**The Full Name Rule.** The name is always written Ọjà, with the dot below and the grave accent, in every face and every size.

## Layout

The landing is a full-bleed, square-cornered photo hero that fills the viewport (100svh, never under 36rem) with the frosted pill nav at its top, the headline and two pill actions (lime primary, white-outline secondary) at left on a dark green scrim; its content spans the full width with 5vw side margins (20–32px on small screens). Below 768px the text sits at the photo's foot. Under the hero: a languages strip (the five language names as large muted wordmarks), then a two-tone statement headline with a small pill photo set into the text, then the how-it-works tabs and the rules. Content sections sit in a 72rem column with 20–32px side padding and 96px between sections; the rules section is a two-column grid (text and accordion beside a 28px-rounded photo).

The board is a 96rem column inset 12–32px. A header card (lot and place at left, countdown stub at right), a status ribbon, then a buyer grid that auto-fills columns of at least 9.75rem beside a 19rem decision or Deal Sheet column at 1024px and up. Buyer cards share a fixed height so a row reads as one market. Gaps are 10–16px throughout; card padding is 16–20px.

## Elevation & Depth

Depth is soft and green-tinted: cards lift off the field with a two-layer shadow whose colour is the ink itself at low alpha. There are no hard or offset shadows. Two levels only: resting cards, and floating elements that matter now (the lead and winning buyer cards, the Deal Sheet). Inset panels are tonal (Soft Field on white), not shadowed.

### Shadow Vocabulary
- **Card** (`box-shadow: 0 1px 2px rgba(16,38,26,0.05), 0 8px 24px -12px rgba(16,38,26,0.18)`): Every resting card, active tab, accordion row, white pill CTA.
- **Float** (`box-shadow: 0 2px 6px rgba(16,38,26,0.08), 0 24px 48px -20px rgba(16,38,26,0.35)`): The leading and winning buyer cards.

### Named Rules
**The Glass Over Photo Rule.** Frosted glass (white at 18%, 1px white 35% border, 14px blur) is used only over the photograph, where it keeps the nav and secondary CTA legible. On the field, surfaces are solid.

## Shapes

Everything is rounded and soft; nothing is square. Pills for actions, chips and nav; 12px for message bubbles, inputs and icon tiles; 16px for inset panels, tabs and accordion rows; 22px for cards; 28px for photo panels and the board tray. The logo is the letter Ọ (a ring with a dot below) in Leaf Green on a lime tile rounded at a quarter of its size. The floor line on each buyer card is a dashed 1px rule (8px period) in the current text colour.

## Components

### Buttons
- **Shape:** Fully rounded pills (9999px).
- **Primary:** Card White with Field Ink text, 600, 14–15px, Card shadow; lifts 1px on hover. The main CTA carries a 32px lime circle with an arrow at its right end.
- **Glass:** On the photograph only; white text, glass fill brightening to 25% white on hover.
- **Leaf:** Admin commit actions; Leaf Green with white text, hover Leaf Green Lit.
- **Lime icon button:** 32–44px lime circle with Lime Shadow icon for play/pause; hover Ripe Lime.
- **Focus:** A 2px Leaf Green outline at 3px offset on every focusable element.

### Chips
- **Style:** Pill, 1px border, 12px 500 label, preceded by a 6px status dot. Plain (white, leaf dot), lime, alert (blush with red dot), glass (lime dot).
- **Use:** Status facts only ("Recorded run", "Simulated"). Chips never sit over a heading as a kicker.

### Tab chips
- **Style:** 16px-rounded row with a 36px icon tile and a title plus one-line sub. Inactive: Soft Field, white icon tile. Active: Card White with Card shadow and a lime icon tile. Arrow keys move between tabs.

### Cards / Containers
- **Corner Style:** 22px.
- **Background:** Card White on the field; inset panels in Soft Field at 16px.
- **Shadow Strategy:** Card; Float only for the element that matters now.
- **Internal Padding:** 16–20px.

### Accordion rows
- **Style:** White 16px rows with Card shadow, a 36px Soft Field icon tile, a 15px 500 title, and a plus that rotates to a minus. Native `details`, first row open.

### Inputs / Fields
- **Style:** White, 1px Hairline Strong border, 12px radius, 10px 12px padding.
- **Focus:** Border shifts to Leaf Green.

### Navigation
- **Landing:** Wordmark at left; a glass pill nav centred (current page a white pill with a leaf sprout icon, others white at 90% brightening on hover); a white pill CTA at right. Hidden below 768px.
- **Board and admin:** Wordmark (32px) with a muted lowercase label ("live market", "admin").

### Buyer card (signature)
One buyer's negotiation in a fixed-height 22px card: alias and language code pill; language, state and "simulated" on the metadata line; the last messages bottom-aligned (Ọjà's on Soft Field, the buyer's outlined) with the italic gloss beneath; the offer trail; a dashed floor rule labelled "floor ₦…"; the best price as a figure; and a status line. States: resting (white, Card), lead (white, 2px Ripe Lime ring, Float, Leaf price, lime "Leading" pill), won (Leaf Green, white text, Lime price, lime "Winner" pill), out (Soft Field, no shadow). A new message rises in; a new price clears from blur.

### Deal Sheet
A white card titled "Deal Sheet" with the Simulated chip when relevant, rows of produce, quantity, buyer and pickup, and a Leaf Green 16px panel holding the price in Lime figures.

## Do's and Don'ts

### Do:
- **Do** keep the field pale (#f3f5ef) and cards white, rounded 22px, with the Card shadow.
- **Do** write every headline as a Noto Sans line followed by a Noto Serif Display italic line.
- **Do** set every price, count and clock in tabular numerals.
- **Do** show original-language text first and its English gloss in italic beneath.
- **Do** label anything simulated, with the Guard Red "Simulated" chip on the board and Deal Sheet and "simulated" on each simulated buyer.
- **Do** draw the floor on every buyer card as a dashed rule with its amount.
- **Do** turn the winner's card Leaf Green (#12452b) with a Lime price.
- **Do** credit every photograph: the hero farmer image is owner-supplied and illustrative; the maize photo is Wikimedia Commons, CC BY-SA 4.0, credited in the footer.
- **Do** use only faces that cover ẹ ọ ṣ ụ ị ṅ ɓ ɗ ƙ and the combining tone marks.

### Don't:
- **Don't** use lime on any buyer card other than the leader's and the winner's, or as a large fill.
- **Don't** use Guard Red for anything but guard blocks, the Simulated label, and admin errors or destructive actions.
- **Don't** put frosted glass anywhere but over the photograph.
- **Don't** set an eyebrow or kicker above a heading; dot chips carry status facts only.
- **Don't** use hard or offset shadows, or square corners.
- **Don't** write the name as "Oja" or drop its diacritics.
- **Don't** add a dark theme or a dark dashboard surface.
