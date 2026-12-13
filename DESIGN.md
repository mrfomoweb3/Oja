---
name: Ọjà
description: One agent that haggles for you, in your language. Each buyer is a thermal receipt roll hanging from the stall counter.
colors:
  counter: "#1e1a17"
  counter-raised: "#2a2420"
  counter-line: "#3b332d"
  counter-ink: "#ece6dc"
  counter-mute: "#b5aa9b"
  paper: "#f1f0ec"
  paper-released: "#e4e2dc"
  paper-shade: "#d6d3cb"
  thermal-ink: "#3a3946"
  thermal-ink-mute: "#575563"
  thermal-ink-faint: "#64626f"
  lead: "#0f5a3a"
  lead-hover: "#137049"
  lead-on-counter: "#8fd6b0"
  alert: "#b3261e"
  alert-on-counter: "#ffb4ab"
  focus-ring: "#7fd1a8"
typography:
  display:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "clamp(2.25rem, 4.2vw, 3.5rem)"
    fontWeight: 700
    lineHeight: 1.02
    letterSpacing: "-0.03em"
  headline:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "clamp(1.75rem, 3vw, 2.4rem)"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.025em"
  wordmark:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "22px"
    fontWeight: 800
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    letterSpacing: "-0.025em"
  body:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.375
  gloss:
    fontFamily: "Noto Sans, system-ui, sans-serif"
    fontSize: "11.5px"
    fontWeight: 400
    lineHeight: 1.375
  figure:
    fontFamily: "Noto Sans Mono, ui-monospace, monospace"
    fontSize: "clamp(1.6rem, 2.3vw, 2.25rem)"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "-0.025em"
    fontFeature: "\"tnum\" 1"
  print:
    fontFamily: "Noto Sans Mono, ui-monospace, monospace"
    fontSize: "13.5px"
    fontWeight: 400
    letterSpacing: "-0.01em"
    fontFeature: "\"tnum\" 1"
  print-label:
    fontFamily: "Noto Sans Mono, ui-monospace, monospace"
    fontSize: "11px"
    fontWeight: 700
    letterSpacing: "0.025em"
rounded:
  stamp: "2px"
  paper: "3px"
  control: "4px"
  panel: "6px"
  pill: "9999px"
spacing:
  roll-gap: "14px"
  roll-pad: "14px"
  section: "20px"
  page-x: "20px"
  page-x-lg: "32px"
components:
  button-primary:
    backgroundColor: "{colors.lead}"
    textColor: "#ffffff"
    rounded: "{rounded.control}"
    padding: "12px 20px"
  button-primary-hover:
    backgroundColor: "{colors.lead-hover}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.counter-ink}"
    rounded: "{rounded.control}"
    padding: "12px 20px"
  button-secondary-hover:
    backgroundColor: "{colors.counter-raised}"
  button-icon:
    backgroundColor: "transparent"
    textColor: "{colors.counter-ink}"
    rounded: "{rounded.control}"
    size: "32px"
  button-voice:
    backgroundColor: "{colors.lead}"
    textColor: "#ffffff"
    rounded: "{rounded.pill}"
    size: "44px"
  roll:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.thermal-ink}"
    padding: "12px 14px 0"
  roll-released:
    backgroundColor: "{colors.paper-released}"
    textColor: "{colors.thermal-ink}"
  roll-won:
    backgroundColor: "{colors.lead}"
    textColor: "#ffffff"
  language-chip:
    textColor: "{colors.thermal-ink}"
    typography: "{typography.print-label}"
    rounded: "{rounded.paper}"
    padding: "1px 6px"
  stamp-below-floor:
    textColor: "{colors.thermal-ink}"
    rounded: "{rounded.stamp}"
    padding: "0 4px"
  stamp-simulated:
    textColor: "{colors.alert-on-counter}"
    typography: "{typography.print-label}"
    rounded: "{rounded.paper}"
    padding: "2px 8px"
  ticket-stub:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.thermal-ink}"
    rounded: "{rounded.paper}"
    width: "192px"
    padding: "10px 16px 0"
  input-on-paper:
    backgroundColor: "rgba(255,255,255,0.6)"
    textColor: "{colors.thermal-ink}"
    rounded: "{rounded.paper}"
    padding: "8px 12px"
---

# Design System: Ọjà

## Overview

**Creative North Star: "The Thermal Receipt Roll"**

The page is a dark lacquered stall counter, and every piece of evidence is a strip of thermal paper hanging from it. Each buyer gets a roll that prints the haggle line by line; the farmer's countdown is a ticket stub; the result is a Deal Sheet slip that tears off. Nothing is a dashboard card about the negotiation: the paper is the negotiation, printed in the medium's own monospace, with the original-language words set in Noto Sans and the English gloss in italic underneath.

The system is quiet by construction. Ink is a faded violet-grey, never black. One colour means something: deep green prints only the leading offer and the winner, whose whole roll turns solid green with white print. Alert red appears on the board only for a guard block and the SIMULATED stamp. Everything else is counter brown, paper white and thermal grey, so the eye goes straight to the one green figure.

Density is high but legible at projector distance: rolls hang side by side (auto-fill, 9.75rem minimum), each with its offer printed huge at the foot, and one dashed floor line that prints its value crosses every roll at the same height. The landing page and admin console use the same counter, paper and type at a calmer pitch.

**Key Characteristics:**
- Dark counter ground, bright paper strips with zigzag torn edges hung from a rounded roller bar.
- Mono print for every number, label and status; Noto Sans for human words in every language.
- Green is scarcity: the lead and the winner only.
- Paper feeds downward; nothing slides sideways.
- Tabular figures everywhere (`tnum` on the root).

## Colors

A two-material palette (lacquered counter, thermal paper) with a single meaningful accent and a reserved alarm.

### Primary
- **Market Leaf Green** (lead): the leading offer's figure and status, the winner's solid roll, the sold price on the stub and Deal Sheet, the voice-note play button and the primary call to action. Its hover is **Fresh Leaf** (lead-hover).
- **Pale Leaf** (lead-on-counter): the same meaning carried onto the dark counter, used only for the leading or sold price inside the best-offer ribbon, where deep green would not read.

### Tertiary
- **Guard Red** (alert): guard-blocked lines in the decision tape, the SIMULATED line on the Deal Sheet, the border of the SIMULATED stamp.
- **Coral Print** (alert-on-counter): red text on the dark counter (the SIMULATED stamp text; admin errors, cancel and paused markers).

### Neutral
- **Lacquered Counter** (counter): the page ground everywhere.
- **Raised Counter** (counter-raised): the best-offer ribbon band, the farmer's voice-note panel, hover fills on counter controls and admin rows.
- **Counter Seam** (counter-line): hairline borders on the counter (ribbon edges, landing section rules, table rows, outline buttons).
- **Counter Chalk** (counter-ink): primary text on the counter.
- **Counter Dust** (counter-mute): secondary text on the counter (glosses, meta, footnotes).
- **Thermal Paper** (paper): every paper strip (rolls, stub, tape, Deal Sheet, landing receipt, admin sign-in).
- **Released Paper** (paper-released): rolls whose buyer was released, said stop or timed out. Ink stays full strength on it.
- **Paper Shade** (paper-shade): the hairline around the Deal Sheet thumbnail.
- **Thermal Ink** (thermal-ink): all print on paper; also the paper's selection colour.
- **Faded Ink** (thermal-ink-mute): secondary print on paper (glosses, meta lines, slip keys, trail).
- **Ghost Ink** (thermal-ink-faint): speaker labels, tape timestamps, a below-floor or empty offer figure. Chosen to keep AA on both paper and released paper.

### Named Rules
**The One Green Rule.** Green prints only the current lead and the winner (and the primary action that starts a market). If two things are green, one of them is wrong.

**The Alarm Is Rare Rule.** On the board, red is reserved for guard blocks and the SIMULATED stamp. A decline, a timeout or a below-floor offer is not an alarm; it prints in grey.

**The Full-Strength Ink Rule.** State is carried by paper tone and wording, never by fading the whole roll. Released rolls switch to Released Paper with ink unchanged; no opacity on paper surfaces.

## Typography

**Display Font:** Noto Sans (with system-ui), weights 400 to 800
**Label/Mono Font:** Noto Sans Mono (with ui-monospace), weights 400, 500, 700

**Character:** Noto is the only family because it covers every Yorùbá, Igbo and Hausa letter and the combining tone marks; the sans carries human speech, the mono is the printer. Bold, tightly tracked sans headlines sit against small, wide-tracked mono print.

### Hierarchy
- **Display** (700, clamp 2.25 to 3.5rem, 1.02, -0.03em, balanced): the lot on the board ("20 bags of maize · Zaria"); the landing hero runs larger (clamp 2.6 to 4.75rem, 0.98).
- **Headline** (700, clamp 1.75 to 2.4rem, tight): landing section heads.
- **Wordmark** (800, 22px, tight): "Ọjà" set in type, with a muted 13px context word beside it ("live market", "admin"). Always with diacritics.
- **Title** (700, 15px): buyer alias at the top of a roll.
- **Body** (400, 13px, 1.375): message text on a roll, in its original language; 16px in the farmer's voice-note panel, 16 to 18px in landing prose (max about 36rem).
- **Gloss** (400 italic, 11.5px): the English line under every non-English message.
- **Figure** (mono 700, clamp 1.6 to 2.25rem, line-height 1): the offer at the foot of each roll; the stub value (2rem) and Deal Sheet price (2.4rem) use the same voice.
- **Print** (mono 400, 13.5px): Deal Sheet and receipt rows, offer trail, replay caption.
- **Print Label** (mono 700, 10 to 12px, uppercase, wide tracking): field labels that name the value beside them (stub label, floor line, speaker, status line, table heads).

### Named Rules
**The Printer Speaks Mono Rule.** Every price, count, clock, status and field label is mono with tabular figures. Human words, in any language, are never mono.

**The Original First Rule.** The original-language text is the body; English is the italic gloss beneath it, smaller and muted, tagged `lang="en"`.

## Layout

The board is a full-width counter (20px gutters, 32px from lg). From top: header (wordmark and stamp row, lot and floor at left, ticket stub at right, voice-note panel capped at 64rem), then the best-offer ribbon bleeding edge to edge as the counter's own edge, then the rolls. Rolls hang in an auto-fill grid (minimum 9.75rem, 14px column gap, 24px row gap) so up to about five hang per row on a laptop. At lg a 17rem right column holds the decision tape while the market is open; at close the Deal Sheet slip replaces it, with a link to bring the tape back. Roll height is `clamp(25rem, 100dvh - 22rem, 34rem)` so the floor line lands at one height across all rolls; the compact landing embed uses 23rem.

The landing page centres a 72rem column: hero headline with a 22rem receipt at right, the compact replay board, then a two-column "how it runs / rules" section of ruled lists. Admin reuses the 72rem column with a ruled data table. Below lg everything stacks; rolls keep their minimum width and wrap.

## Elevation & Depth

Depth is physical, not interface. The counter is flat; paper strips are the only lifted objects, lit from above.

### Shadow Vocabulary
- **Hanging paper** (`box-shadow: 0 1px 0 rgba(255,255,255,0.6) inset, 0 10px 24px -8px rgba(0,0,0,0.55), 0 2px 4px rgba(0,0,0,0.35)`): every paper strip.
- **Roller bar** (`linear-gradient(180deg, #4a413a, #2b2420 55%, #171310)` with `box-shadow: 0 3px 6px rgba(0,0,0,0.5)`): the 12px rounded bar each roll, tape and slip hangs from, 5px wider than the paper on each side.

### Named Rules
**The Only Paper Lifts Rule.** Nothing on the counter casts a shadow except paper and its roller. Panels on the counter separate by a raised tone and a seam line.

## Shapes

Paper is square-cornered at the top (3px at most) and torn at the bottom: a CSS mask cuts a zigzag (9px teeth at the foot; a 7px top variant exists). Dividers on paper are dashed tear lines (8px period, 1px), drawn in current colour at about a third of ink strength; the floor line is the same dash with its value printed at the right. Stamps (BELOW FLOOR, language chips) are thin current-colour borders with 2 to 3px corners. Controls on the counter use a 4px radius; the voice-note play button and connection dot are the only circles.

## Components

### Buttons
- **Shape:** gently squared (4px).
- **Primary:** Market Leaf Green with white 16px semibold text, 12px by 20px, Fresh Leaf on hover, colour transition only.
- **Secondary:** transparent with a Counter Seam border and Counter Chalk text; hover fills Raised Counter.
- **Icon control:** 32px square, seam border, used for replay step and play controls.
- **Voice note:** 44px green circle with a play or pause icon, the board's primary action.
- **Text actions on paper:** underlined Faded Ink, darkening to Thermal Ink on hover ("Show the decision tape").

### Receipt Roll (signature)
The unit of the board. Roller bar, then a torn paper strip: alias (title) and a bordered mono language chip; mono meta line (language, state, "simulated"); a dashed tear; the latest four messages feeding in from the bottom with a fade mask at the top, each with a ghost-ink speaker label, original text and gloss; then the foot: offer trail, the floor line with its printed value, the offer figure, its unit line and the status line in print-label caps above a hairline. Lead rolls print the figure and status in green; the won roll turns solid green with white print and translucent white rules; released rolls switch to Released Paper; an offer below the floor prints in Ghost Ink with a BELOW FLOOR stamp.

### Ticket Stub
A 192px torn paper stub at the header's right that always prints a value: "Closes in" and the clock while open, "Confirming" and the leading price, "Sold, a bag" and the price in green at close, or "No deal yet" and 0:00.

### Best-Offer Ribbon
A full-bleed Raised Counter band between seams: "Leading: Buyer A at ₦34,500" with the price in Pale Leaf mono, then muted facts (vs floor, uplift on the first offer, buyers and languages). It is a polite live region.

### Decision Tape and Deal Sheet
The tape is a paper strip of timestamped decisions; guard blocks print bold Guard Red with a shield icon, the deal line bold green. At close the Deal Sheet slip (rises in) replaces it: key/value print rows, a dashed tear, the price in green figure type, totals, a plain-language note and a thumbnail link to the sheet sent to the farmer.

### Stamps
SIMULATED: mono caps on the counter, Guard Red border over a 15% red wash, Coral Print text. BELOW FLOOR: Thermal Ink caps in a thin current-colour box.

### Inputs / Fields
On paper only (admin sign-in): translucent white fill, 30% ink border, 3px corners, border turns green on focus; label in print-label caps above.

### Navigation
Typographic wordmark left, one muted text link right ("Watch a market →", "Sign out") that brightens to Counter Chalk on hover. No bars or backgrounds.

### Motion
Paper feeds downward: a new line enters with `feed` (6px drop, blur 1.2px to sharp, 420ms), a changed figure inks in with `figure-in` (600ms), the Deal Sheet rises 24px in 700ms, all on `cubic-bezier(0.16, 1, 0.3, 1)`. Won rolls change colour over 700ms. With reduced motion, all three animations and every transition are off and the tape scrolls without smoothing.

## Do's and Don'ts

### Do:
- **Do** hang every piece of evidence (offers, clocks, results) on Thermal Paper from a roller bar, with a torn bottom edge.
- **Do** print every number in Noto Sans Mono with tabular figures, and keep the floor value printed on the floor line.
- **Do** show original-language text first, with the English gloss in italic beneath it.
- **Do** keep released rolls on Released Paper with full-strength ink, and print below-floor offers in Ghost Ink with a BELOW FLOOR stamp.
- **Do** keep an always-present value in the ticket stub.
- **Do** keep reduced motion fully static: no feed, ink-in, rise or colour transitions.

### Don't:
- **Don't** use green for anything but the lead, the winner and the action that starts a market.
- **Don't** use red on the board for anything but guard blocks and the SIMULATED stamp.
- **Don't** fade a roll with opacity to show it is out; change the paper tone and the status words.
- **Don't** slide anything sideways; paper only feeds down.
- **Don't** use pure black ink or a white page; the ground is the counter and the ink is thermal grey.
- **Don't** set the name without its diacritics (Ọjà), or use a face without full Yorùbá, Igbo and Hausa coverage.
- **Don't** celebrate the win with confetti or bursts; the green roll and the Deal Sheet are the whole win state.
