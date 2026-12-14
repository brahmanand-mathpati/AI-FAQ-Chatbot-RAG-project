# Design

The visitor has one question, often on a phone, often worried. The page should answer it in a glance and prove the answer is the clinic's own.

## Ideas

- **The question box is the first screen.** No landing page in front of it.
- **The answer is the largest thing on the page.** "Rs 600" first, the sentence after it.
- **The document sits beside the answer** with the passage marked, the way a receptionist turns the fee sheet around and points.
- **Yellow means evidence.** Only the answer, its source numbers and the marked passage use it.
- **A neem branch** is the one picture. The street and the clinic are named after the tree.

## Colour

| Name | Value | Use |
| --- | --- | --- |
| Leaf | `#d3eab8` | First screen, document side |
| Ink | `#10301c` | Text |
| Soft | `#456150` | Second-level text |
| Deep | `#14502c` | Buttons, focus ring |
| Marker | `#ffce2e` | Evidence only |
| Alert | `#ad2317` | Emergency, errors, Remove |

There is no dark version. The green field is the brand.

## Type

- **Anek Latin** for the interface. One variable file covers every weight and width.
- **Martel** for document text only, so a visitor can tell the clinic's words from the bot's.
- The very large size is for facts from the documents and for urgent replies. Small talk is set at 24px, so a friendly sentence never looks like an official answer.

## Layout and motion

- Wide screens show the chat and the document side by side. On phones the document slides up over the chat.
- The question box moves from the middle of the first screen to the bottom of the chat, so it is clear where it went.
- The marker sweeps once across the passage. While the bot is reading, the same sweep repeats, and stops when the answer arrives.
- With reduced motion turned on, nothing moves.

## What was studied

- Perplexity: the question box as the first screen
- Superpower: one key figure shown very large
- Radial: one large picture that belongs to the brand
- Nielsen Norman Group: guidance on AI chat and showing sources

No layout, text or artwork was copied. The branch is drawn by code for this project.
