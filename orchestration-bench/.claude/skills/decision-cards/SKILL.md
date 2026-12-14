---
name: decision-cards
description: Make, send, update and read decision cards, the firm's way of getting the client's input on his phone. Use whenever something needs the client's decision, review or feedback (mockups, plans, sets of choices, storyboards), and when he says he has answered cards ("done").
---

# Decision cards

Decision cards are a claude.ai page the client answers on his phone. Each card holds one decision. Firm rules 3, 6 and 7 (`FIRM.md` §2) apply.

## What a good set looks like

- **One decision per card.** Lead with the question. Then add one or two lines of "why it matters": only what he needs to decide, nothing more.
- **Two to four options, with the recommended one marked** (`"rec": true`). Each option gets a one-line trade-off (`tr`). Put longer explanation in `detail`, which he opens only if he wants it. Base the options on your best judgment, not on padding.
- **Add key facts as `points`**: a short plain list.
- **Add a picture (`image`) only when it truly explains something:** a screenshot, a mockup, a before-and-after, a real diagram. Never turn text into bubbles, chips or boxes (client decision 2026-11-13). The `visual` field takes raw HTML or inline SVG for a real diagram; leave it out otherwise.
- **"Something else", notes, voice, photos and "Talk it through first" are on every card automatically.** Don't add your own free-text questions.
- Plain names, no task numbers.

## Make and send

1. Copy `template.html` (next to this file) to the project, at `docs/cards/<deck-id>.html`. The deck id is a short slug with a number, such as `storage-1`, and is never reused.
2. Edit only the `<title>` (a two-to-four-word name) and the JSON in `<script id="deck">`. The one exception: where the project's Designer has restyled the cards, use the colours, type and spacing in `specs/style.md`; never change how the cards work or save answers. Each card takes these fields:
   - **always:** `id`, `topic`, `q`, `why`, `options[]`
   - **optional:** `points[]`, `image{src,alt,caption}`, `visual`, `multi`, `updated`
   - **each option:** `id`, `label`, `tr`, plus optional `rec` and `detail`
   - Images must be embedded (a `data:` URI) or uploaded to the page's assets. Never link to separate files.
3. Check it once at phone width (390px), in light and dark, with Playwright. Then publish it with the Artifact tool:
   - `capabilities: {"db": {}, "dictation": {}, "assets": {}}`
   - `icon: "cards"`
   - a one-sentence `description`
4. Check the answer store once: `ArtifactData` `list` on collection `responses` should be empty. If the session can't read the store (cloud sessions can be refused), note it and go on.
5. Commit the page file. Add it to the project's card index (in `specs/decision-log.md`) with its link, the date sent and its deck id.
6. Tell the client in chat with the link, and send a phone notification (`PushNotification`, one line saying what the cards decide). If step 4 showed the store can't be read, also tell him to tap **Copy answers** on the sent screen and paste the text into the chat.

## Read the answers

When the client says "done", or otherwise asks you to read the answers:

1. `ArtifactData` `get`: collection `responses`, doc id = the deck id. If the session can't read the store, ask the client to tap **Copy answers** on the cards' sent screen and paste the text into the chat. The pasted text starts with "Answers to cards <deck id>" and holds the same answers; treat it exactly like the stored document. The stored document holds:
   - `answers.<card id>`, with:
     - `choice`: option ids; `_other` means "Something else", with its text in `other`
     - `note`
     - `photos[]`: asset `url`s
     - `discuss`: true means he wants to talk it through first
   - `overall` and `overallPhotos`
   - `status`: `submitted` once he has sent it
2. Act on the answers, stored or pasted, without playing them back. The review screen before sending is the client's check (client decision 2026-11-13). Raise only these in chat:
   - cards he flagged "Talk it through first"
   - a note or "Something else" answer you genuinely can't read one way
   Then say briefly what you're doing next.
3. Have the Auditor's record updated: the decision log entry names the deck id.

## Fix a sent page (rule 6)

- Small fixes only: typos, a broken picture, unclear wording.
- Add `"updated": "<what changed>"` to the card. Republish from the same file path, leaving out `capabilities` so the stored ones stay.
- Never change or remove an option id or label the client may have answered.
- Anything bigger goes out as a new deck with a new id.
