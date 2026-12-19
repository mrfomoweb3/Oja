# Demo video: recording plan (≤ 2:00)

Goal: one real deal on Telegram, the farmer told in Hausa, plus the Live Board showing many buyers at once.
Post on X with **#zurahack** and tag **@zura_hack**, then paste the post link in the Zura workspace.

## 0. Before you record (15 min)

**Phones and accounts:**
- **Farmer phone:** a Telegram account signed up as a *farmer*, language **Hausa**, state **Kaduna**.
- **Buyer phones (2–3):** accounts signed up as *buyers* for **maize**, state **Kaduna**.
  - Use one buyer in **Yorùbá** and one in **Pidgin** or **Igbo**, so several languages show on screen.
  - Real friends are best. If you use your own second account, that's still a real person on a real phone.
- On each buyer phone, send `/voice` once if you want voice replies.

**Clean up:**
- **Delete old test markets** in the admin console (https://web-production-96d2274b.up.railway.app/admin → Delete). An old open market for the same farmer gets in the way.
- **Do Not Disturb on** for every phone. Hide notifications from other apps.

**Screens and tools:**
- **Mac:** open the Live Board replay in one Chrome window: https://web-production-96d2274b.up.railway.app/live/demo. Zoom the browser to 110–125% so the text is readable in the video.
- **Recording tools:**
  - iPhone screen recording (Control Centre → ⏺) on the farmer phone, and on one buyer phone if you can;
  - Mac: Cmd + Shift + 5 → "Record selected portion" for the Live Board.
- **Editing:** CapCut or iMovie. Add captions; many judges watch muted.

## 1. Shot list

| Time | Show | What happens / what you do | Voice-over (English) |
|---|---|---|---|
| 0:00–0:10 | Title card or the landing photo | — | "Farmers in Nigeria sell to whoever comes first. They don't have time to call ten buyers and haggle. Ọjà does it for them." |
| 0:10–0:25 | **Farmer phone**, Telegram | Hold the mic and send the voice note in Hausa (line below). Ọjà replies in Hausa, voice and text. | "One voice note, in Hausa. Ọjà understands the crop, how many bags, where, and the lowest price." |
| 0:25–0:45 | **Buyer phones** | Each buyer gets the offer in their own language, with Ọjà saying it is an AI. Buyer 1 offers low, e.g. "25k". Ọjà counters. | "Every matching buyer is contacted at once, each in their own language." |
| 0:45–1:05 | **Live Board replay** (Mac) | Let it play: six buyers in five languages, offers rising, the decision tape. Keep the **SIMULATED** badge in frame. | "Here's a recorded run with six simulated buyers. Ọjà only uses real offers as leverage, never goes below the farmer's floor, and explains every decision." |
| 1:05–1:25 | **Buyer phone** | The buyer replies "yes" / "I go take am" to Ọjà's counter. Ọjà asks them to confirm (Yes/No); they tap **Yes**. | "A buyer accepts. Ọjà confirms with them…" |
| 1:25–1:40 | **Farmer phone** | The farmer gets "Albishir…" (good news) with the price and total, then the Deal Sheet PDF and the voice note in Hausa. Show the "next steps" message: the buyer pays the farmer directly. | "…and the farmer hears the result in Hausa, with a Deal Sheet. The buyer pays the farmer directly. Ọjà never touches the money." |
| 1:40–1:50 | **Farmer phone** | Send `/prices` and show the chart. | "Farmers can also check market rates: Ọjà's real deals next to official NBS prices, labelled with source and date." |
| 1:50–2:00 | End card | "Ọjà · One voice note. Every buyer. Best price. · #zurahack @zura_hack · t.me/ojafarmers_bot" | "Ọjà. One voice note. Every buyer. Best price." |

**Farmer's voice note (Hausa), read naturally:**
> Ina da buhu ashirin na masara a Zaria. Ba zan sayar ƙasa da naira dubu talatin a buhu ba.

*(I have twenty bags of maize in Zaria. I won't sell below thirty thousand naira a bag.)*

**If you don't have a Hausa speaker:** the farmer can speak Pidgin instead, e.g.
> I get twenty bags of maize for Zaria. I no go sell below thirty thousand naira per bag.

Change the voice-over to "One voice note, in Pidgin."

**Buyer lines that work well:**
- First offer: "I fit pay 25k per bag." / Yorùbá: "Ẹgbẹ̀rún mẹ́ẹ̀ẹ́dọ́gbọ̀n ni mo lè san." (₦25,000)
- Accept: "Yes, I go take am for that price." / Yorùbá: "Ó dáa, mo gbà."

## 2. Honesty on screen (required)

- The Live Board replay uses **simulated buyers**. Keep the red "Simulated" badge visible and say "simulated" in the voice-over (the line above does).
- The Telegram part must be real phones and real messages. Don't stage or edit the bot's replies.
- Don't show phone numbers in the video. Blur them if the contact message is on screen.

## 3. If something goes wrong

| Problem | Fix |
|---|---|
| The bot replies slowly or with a plainer message | That's the Groq free-tier limit. Wait 30 s and continue; a paid Groq plan removes it. |
| No buyers were contacted | Check the buyers chose maize and Kaduna in /profile, and that the farmer said Zaria/Kaduna. |
| The farmer gets a read-back question ("Is this right?") | Tap **Yes**. It's a safety check when it isn't sure of the price. That's fine to show. |
| An old market interferes | Delete it in the admin console and send the voice note again. |

## 4. X post (copy, then attach the video)

> Farmers in Nigeria sell to whoever comes first. Ọjà changes that.
>
> One voice note in Hausa, Yorùbá, Igbo or Pidgin → Ọjà negotiates with every matching buyer at once, in each buyer's language, and closes the best deal above the farmer's floor. It never touches the money.
>
> Try it: t.me/ojafarmers_bot
>
> #zurahack @zura_hack

## 5. Submit

1. Post on X and copy the post link.
2. Paste the link in the Zura workspace together with the repo link.
3. Press **Submit** before **Sun 20 Dec, 23:59 WAT** (target 20:00).
4. Open the repo, the Live Board and the landing page in a private window to check they load.
