# Handover template

Copy this into a handover .md. Fields marked **required** trigger a question when missing; everything else has a default.

```markdown
# Deck handover

## Purpose
- Decision or outcome sought (required): e.g. "Steering committee approves the deal desk mandate and the Q1 price list"
- Audience (required): who, seniority, what they already know, what they will push back on
- Density (required): pre-read | live
- Slide cap (required): e.g. 8 content slides plus appendix

## Message
- Governing message (optional; Claude drafts one if absent): one sentence, the answer
- Supporting messages (optional): 3 to 5 sentences that prove the governing message
- Must include: slides, numbers or framings that have to appear
- Must avoid: topics, words, comparisons to leave out

## Evidence (required: data, or explicit permission for illustrative numbers)
- Data: paste tables, attach files, or name the source
- Sources to cite on slides: short form, e.g. "Helix ERP invoice data FY23-FY26"
- Known counter-evidence or weak spots: what a sceptic would raise
- Illustrative data allowed: yes | no

## Format
- Deck title and author (author is written into file and chart workbook properties)
- Brand colours (optional): hex codes for navy / accent; default house palette
- Shape language (optional): square (consulting, default) | rounded (tech)
- Screenshots or product images (optional): file paths for product_frame slides
- Stickers (optional): Draft | Preliminary | Illustrative | For discussion
- Acronyms the audience knows (optional): these are not flagged for expansion
- Language: en-GB (default) | en-US | de-DE
```

## How Claude uses it

| Field | Effect |
|---|---|
| Decision sought | Governing message and the final slide's ask |
| Audience | Archetype choice and how much evidence each slide carries |
| Density | `pre-read`: 12pt body, 170 body words per slide; `live`: 16pt body, 60 body words |
| Slide cap | Hard limit for the ghost deck; overflow goes to an appendix proposal |
| Counter-evidence | Goes into the evidence log `counter` column and shapes caveats on slides |
| Illustrative allowed | `no` means Claude asks for data instead of inventing numbers |
| Brand colours | `deck.palette` override |
| Shape language | `deck.shapes` |
| Known acronyms | `deck.known_acronyms` |

## Chat mode

When the user says to use the chat as the handover, Claude extracts the same fields from the conversation, shows the filled template as a short table, and asks only for required fields that are still missing.
