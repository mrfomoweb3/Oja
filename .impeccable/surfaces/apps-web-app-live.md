---
version: 1
slug: "apps-web-app-live"
primary_target: "apps/web/app/live"
related_targets: ["apps/web/app/page.tsx","apps/web/app/admin"]
---

# Live Board (/live/[listingId]) — surface brief

Scope: the public Live Negotiation Board (spec §13.1), the demo screen. Mode: Experience. Related surfaces share the world: landing `/` (Persuade) and admin `/admin` (Operate, quieter rendition).
Audience: hackathon judges and the demo audience on a laptop or projector (confirmed). Job: within seconds see one voice note fan out into parallel negotiations in several languages, watch offers climb against the floor, and see the best deal win calmly.
Content: listing header (lot, place, floor, the farmer's original voice note + transcript + English gloss, deadline countdown), one card per buyer (alias, language chip, state, latest bubbles in the original language + gloss, current offer, status), best-offer ribbon, decision timeline, win state with the Deal Sheet. Anonymised; SIMULATED label when demo buyers are present.
Constraints: SSE updates within 1 s; WCAG AA; keyboard; prefers-reduced-motion; diacritics render.

## Direction contract

THESIS: Each buyer is a thermal receipt roll hanging from the stall counter, printing the haggle line by line; the deal is the receipt that tears off. It refuses the dark ops dashboard of equal cards with status pills.
OWN-WORLD: Dark lacquered stall-counter ground (#1e1a17 family) under bright thermal paper strips (#f1f0ec) with zigzag torn edges; violet-grey thermal print (#3a3946) for everything but the lead; deep green (#0f5a3a) prints only the leading offer and the winner, whose roll goes solid green with white print; alert red only for guard blocks. Printed lines are mono (the medium's real type); the original-language text is Noto Sans; one dashed floor tear line crosses every roll at the same height.
STORY: The visitor understands one voice note reached every matching buyer at once, in their own languages; believes the prices are real and the floor is never crossed (the floor line, the guard lines in the timeline); watches the lead change and the winner turn green, then sees the Deal Sheet.
FIRST VIEWPORT: Top header strip at full width: the lot in big type ("20 bags maize · Zaria"), floor, the farmer's voice note (play) with the Hausa transcript and English gloss, the deadline countdown printed as a ticket stub at right. Below it, the rolls hang side by side across the width (up to 5 per row on desktop), each roll's offer printed huge at its foot, the floor tear line crossing them all. The best-offer ribbon prints as the counter's own edge between header and rolls. A narrow decision tape at the right edge scrolls the timeline. Primary action: play the farmer's voice note.
FORM: Thermal Receipt Roll, my grounded list position 4 of 7 (assigned by the roll). seed:ef6bcefe3361655b. Signature interaction: a new line prints into a roll (a paper-feed motion of a few px plus ink-in); motion grammar: paper feeds downward, nothing slides sideways; reduced motion: lines appear without feed.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
