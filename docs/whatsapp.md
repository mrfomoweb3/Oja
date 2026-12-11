# WhatsApp: why it is off for the MVP

`WhatsAppAdapter` implements the same `ChannelAdapter` protocol as Telegram but is disabled (`WHATSAPP_ENABLED=false`).

- **24-hour window.** Free-form messages are only allowed within 24 hours of the user's last message. Ojà's core move is to message buyers *first* about a new listing, which on WhatsApp requires pre-approved message templates.
- **Per-message pricing.** From 1 Oct 2026 Meta charges per message, including replies inside the customer service window. A 10-buyer negotiation is dozens of messages per listing.
- **Telegram** is free, supports voice notes natively, and lets every party opt in with `/start`.

## Post-hackathon path
1. Utility templates: "new buyer request" (commodity, quantity, town) and "deal confirmation".
2. Template-initiated threads; free-form negotiation inside the 24 h window.
3. Same agent engine; only the adapter changes.
