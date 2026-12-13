---
version: 1
slug: "apps-web-app-live"
primary_target: "apps/web/app/live"
related_targets: ["apps/web/app/page.tsx","apps/web/app/admin"]
---

# Ọjà web — Live Board, landing, admin — surface brief

Scope: landing `/` (Persuade), Live Board `/live/[listingId]` and `/live/demo` (Experience, the demo screen), admin `/admin` (Operate, quietest rendition). One world across all three.
Audience: hackathon judges and the demo audience on a laptop or projector (confirmed); admins for the console. Job: within seconds see one voice note fan out into parallel negotiations in several languages, watch offers climb against the floor, and see the best deal win calmly.
Content: listing header (lot, place, floor, the farmer's voice note + transcript + English gloss, countdown), one card per buyer (alias, language, state, latest messages in the original language + gloss, offer trail, current offer, status), best-offer ribbon, decision timeline, win state with the Deal Sheet. Anonymised; SIMULATED label when demo buyers are present.
Constraints: SSE updates within 1 s; WCAG AA; keyboard; prefers-reduced-motion; Yorùbá/Igbo/Hausa diacritics render (Noto families only).

## Direction contract

THESIS: Ọjà is the open field and the clear sky over it: a farmer's market made calm and legible. Soft white cards sit on a pale field under a real photograph of a northern-Nigerian farmer in his field (hero image supplied by the owner); it refuses both the dark ops dashboard and the old dark stall-counter receipts.
OWN-WORLD: Pale green-white field (#f3f5ef) and white cards (rounded 20–28px, soft offset shadow); deep green-black ink (#10261a) with grey-green secondary; lime (#c9f158) is the one accent: the logo tile, the active chip's icon tile, the lead marker; the winner's card goes deep green (#12452b) with a lime price. Frosted-glass pill nav only over the photograph. Headlines pair Noto Sans (dark green, tight) with a Noto Serif Display italic second line. Figures in Noto Sans tabular. Lucide icons in soft rounded tiles.
STORY: The visitor sees a real farm, reads "Send one voice note / Ọjà haggles with every buyer", watches six buyers bargain in five languages on the board, believes the floor is never crossed (floor line on every card, the rules list), and opens the full board or the Telegram bot.
FIRST VIEWPORT: Landing: a full-width rounded photo panel inset 12–16px from the viewport edges (the farmer, face kept clear of text); frosted pill nav at its top (lime logo tile + Ọjà, pill links, white pill CTA "Watch a market" at right); white headline (sans line + italic serif line) at left on a dark scrim; a white result card (sold price, floor, buyers, languages) floating bottom-right on the crops (below 1280px the text sits at the photo's foot and the card moves under the photo). Board: header card with lot in big sans + italic serif place, the farmer's message panel (a lime play button appears only when real audio exists; the recorded demo has none and shows the text), countdown card at right (reads "Market · Closed" once sold); buyer cards in a grid below.
FORM: seed: none (pinned) — "this how the ui should look" with the user's reference screenshot (frosted pill nav over a sky-and-crops photo hero, lime logo tile, sans + italic serif headline, icon-tile tab chips, accordion rows, rounded photo cards). Signature interaction: on the board a new message rises into its card (4px lift + fade) and the lead card's lime marker moves to the new leader; reduced motion: no movement.
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
