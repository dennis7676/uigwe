# Implementation hand-off: Handwritten recipe converter

Contract version 6, contract hash `sha256:2ecd8f602478d35904c1294ba1ccbd2b8b6d367231ae8ec8425fdfd9acadfd43`. This document was made from that version of the contract. When the contract changes, make it again.

## Rules for the implementer

1. Do not build the steps listed under "Left out". They are handed over again once they are answered or confirmed.
2. What is listed under "Proposals" is not decided. Do not build it as a decision.
3. If you need a decision that this document does not give, do not make it yourself. Send the question back with the form at the end and stop that step.
4. A field that says "not decided" is a blank. Do not fill it in to build; send it back with the same form.

## What the implementer may decide

The implementer decides the technical means that do not change what the user sees or goes through: libraries, the inner structure of storage, how parts talk to each other (for example whether the page asks for the result again and again or the server tells it, which sending service a text message goes through) and where files live. List what you decided on the form "Decided by the implementer" at the end and send it back.

The implementer does not decide the following. When one of these is needed, send it back with the hidden decision form and stop that step.

- the words the user reads and their order
- how long the user waits and what they see meanwhile
- what happens after a failure
- how long anything is kept
- who can see what

## At a glance

None of the 10 steps can be built now. By verdict: 0 can be built now, 0 build after an earlier step, 1 build after a choice, 0 after confirming and 9 need an answer first. The text lists 10 steps in the service, 10 steps in all.

Answering question 5 lets 1 step be built now. The question touches 10 steps.

## Scope to build now

No step can be built now.

Answering question 5 lets 1 step be built now. The question touches 10 steps.

## Left out

- Step "Has a card photo": needs an answer first. question 5 (needs planning): How does the uploader get the card photo into the page: only by choosing a file, or also by taking it with the phone camera.
- Step "Upload the photo": needs an answer first. question 6 (needs planning): What does the upload page show right after the upload, and when the upload itself fails. earlier step "Has a card photo" (waits for that step): that step: needs an answer first.
- Step "Recognize the text": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept. proposal 1 (needs checking): Waiting screen. proposal 6 (needs checking): Text message with a link. assumption 2 (needs checking): Recognition usually finishes in about 90 seconds. earlier step "Upload the photo" (waits for that step): that step: needs an answer first.
- Step "Page still open?": needs an answer first. question 7 (needs planning): When the text is ready, which page counts as still open: only the same tab, a page the user reloaded, or the page opened again on another device. earlier step "Recognize the text" (waits for that step): that step: needs an answer first.
- Step "Correct the text": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept. question 8 (needs planning): When can the uploader share the link: at any time after correcting, or only after marking the recipe as finished. proposal 2 (needs checking): Photo next to the text. proposal 5 (needs checking): Delete button. proposal 6 (needs checking): Text message with a link. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Page still open?" (waits for that step): that step: needs an answer first.
- Step "Print a clean card": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept. proposal 6 (needs checking): Text message with a link. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Correct the text" (waits for that step): that step: needs an answer first.
- Step "Card printed": needs an answer first. question 9 (needs planning): What does the uploader see after printing the card, and can they print again or keep correcting. earlier step "Print a clean card" (waits for that step): that step: needs an answer first.
- Step "Away from the page": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. proposal 6 (needs checking): Text message with a link. earlier step "Page still open?" (waits for that step): that step: needs an answer first.
- Step "Share the link": build after a choice. question 3 (needs a choice): How does an owner invite a relative to edit. earlier step "Correct the text" (waits for that step): that step: needs an answer first.
- Step "Read and print": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept. proposal 6 (needs checking): Text message with a link. earlier step "Share the link" (waits for that step): that step: build after a choice. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Correct the text" (waits for that step): that step: needs an answer first. earlier step "Print a clean card" (waits for that step): that step: needs an answer first.

## Decisions and their sources

- **Background job**: Upload returns at once with a job; recognition runs as a background job that continues if the page is closed.
  - Source: "Text recognition runs in the background and usually takes about 90 seconds."
  - Source: "The user can leave the page while the text is being prepared."
- **Edit screen**: The uploader corrects the recognized text on an edit screen and prints a clean card from it.
  - Source: "When the text is ready, the user can correct it and print a clean card."
- **Shared link page**: The shared link opens a read-only recipe page with a print button.
  - Source: "Anyone with the shared link can read the finished recipe."
  - Source: "No. Relatives can read and print, but they cannot edit unless the owner invites them."
- **Photo retention**: Photos are deleted 30 days after upload.
  - Source: "Photos are deleted 30 days after upload."
- **Delete with recipe**: Deleting a recipe deletes its photo in the same action.
  - Source: "Delete the photo too, if the user deletes the recipe."
- **Accuracy target**: The recognition target stays at 95% accuracy, as the PRD says. Whether recognition reaches it is measured on real handwritten cards.
  - Source: "Recognition must reach 95% accuracy."
  - Source: "We have not tested it on handwriting."
- **Unreadable photo**: When recognition fails or the photo cannot be read, the page says so at once and asks for a clearer photo. A photo that could not be read is not kept.
  - Source: "Answer: If the photo cannot be read, say so right away and ask for a clearer photo. Do not keep a photo that could not be read."

## Proposals (not decided)

No source says these; the agent filled them in. Do not build them until the user confirms.

- Proposal 1. Waiting screen: While recognition runs, the page shows a 'preparing text' message without a percentage, and says the user may leave. (needs checking)
  - Why proposed: The source says only that the user may leave the page. The wording of the waiting message and showing no percentage are the agent's proposal.
- Proposal 2. Photo next to the text: The edit screen shows the card photo next to the recognized text. (needs checking)
  - Why proposed: The source says the user corrects the text. Showing the photo beside it, so the user can compare, is the agent's proposal.
- Proposal 3. Daily cleanup: A cleanup job runs once a day and deletes photos 30 days after upload. (needs checking)
  - Why proposed: The source fixes the 30 days, not how or how often the deletion runs.
- Proposal 4. Display rules: No source names colours or type sizes, so default display rules are used until the design studio sets them. (needs checking)
  - Why proposed: Neither the PRD nor the answers name design material.
- Proposal 5. Delete button: The edit screen has a delete button that removes the recipe text and its photo together. (needs checking)
  - Why proposed: The answer to Q4 says the photo goes with the recipe. Where the user deletes a recipe is not in the source.
- Proposal 6. Text message with a link: When the text is ready, send a text message with a link to the edit screen, only if the user gave a phone number. (needs checking)
  - Why proposed: The answer suggests it in a comment after saying that no listed option fits. It is not one of the options, and no source says where the user gives a phone number or that the service sends text messages.

## Assumptions to check

- Assumption 1. Recognition reaches 95% accuracy on handwritten cards. (needs checking)
- Assumption 2. Recognition usually finishes in about 90 seconds. (needs checking)

## Verification contract

Matching design values does not replace checking the purpose of a task. A person checks each item below on the screen and in the result.

### Task "Upload a card and get the text while doing something else"

- [check once the hold is lifted] Reaches the done state "Recognized text open on the edit screen": Recognition finishes and the open page switches to the edit screen
  - Source: "When the text is ready, the user can correct it and print a clean card."
- [check once the hold is lifted] After the failure "Recognition failed": Upload a clearer photo
  - Source: "Answer: If the photo cannot be read, say so right away and ask for a clearer photo. Do not keep a photo that could not be read."
- [check once the hold is lifted] Experience "After closing the page, no way back to the text": Close the page during recognition and try to reach the text again
  - Source: "Text recognition runs in the background and usually takes about 90 seconds."
  - Source: "The user can leave the page while the text is being prepared."
  - Source: "Q1. How does the user find the result after leaving the page?"
  - Source: "We have not decided."
  - Source: "Maybe an email, maybe a list of past uploads."
- [check once the hold is lifted] Experience "After a failure, the uploader sends a clearer photo": Upload a blurred photo and check the message, the button and that the photo is gone
  - Source: "Answer: If the photo cannot be read, say so right away and ask for a clearer photo. Do not keep a photo that could not be read."
  - Source: "The user uploads one photo of a recipe card."
  - Source: "Text recognition runs in the background and usually takes about 90 seconds."
  - Source: "We want a web service that turns a photo of a card into typed text that people can edit and print."
- [check once the hold is lifted] Experience "The open page switches to the edit screen": Time recognition on sample cards
  - Source: "When the text is ready, the user can correct it and print a clean card."

### Task "Read and print a shared recipe"

- [check once the hold is lifted] Reaches the done state "Recipe printed": Opens the link and prints
  - Source: "Anyone with the shared link can read the finished recipe."
  - Source: "No. Relatives can read and print, but they cannot edit unless the owner invites them."
  - Source: "When the text is ready, the user can correct it and print a clean card."
  - Source: "Text recognition runs in the background and usually takes about 90 seconds."
  - Source: "The user can leave the page while the text is being prepared."
- [check once the hold is lifted] Experience "A relative reads and prints, and cannot edit": Open a shared link without signing in and check that no edit control appears
  - Source: "Anyone with the shared link can read the finished recipe."
  - Source: "No. Relatives can read and print, but they cannot edit unless the owner invites them."
  - Source: "Q2. Can relatives with the shared link edit the recipe?"

## What the design studio does

No design assets are named. The display rules are listed under "Proposals" and are not decided.
- Printed card layout and the read-only recipe page. Screens: Edit screen, Shared recipe page.

## Form to send back a hidden decision

When you need a decision this document does not give, fill in this form and send it back.

```
[Hidden decision]
Contract version: 6
Step:
What has to be decided:
Where I looked in this document:
Meanwhile: that step is not built
```

## Decided by the implementer

List what you decided under "What the implementer may decide", one line each.

```
[Decided by the implementer]
Contract version: 6
Step:
Decided:
Why the user sees and goes through the same:
```

## Id table

Names used in the text and the contract ids. The text itself uses no ids.

| id | name |
|---|---|
| DEC-1 | Background job |
| DEC-2 | Proposal 1 |
| DEC-3 | Edit screen |
| DEC-4 | Shared link page |
| DEC-5 | Photo retention |
| DEC-6 | Delete with recipe |
| DEC-7 | Proposal 2 |
| DEC-8 | Proposal 3 |
| DEC-9 | Accuracy target |
| DEC-10 | Proposal 4 |
| DEC-11 | Proposal 5 |
| DEC-12 | Proposal 6 |
| DEC-13 | Unreadable photo |
| HYP-1 | Assumption 1 |
| HYP-2 | Assumption 2 |
| OPEN-1 | question 1 |
| OPEN-3 | question 3 |
| OPEN-4 | question 4 |
| OPEN-5 | question 5 |
| OPEN-6 | question 6 |
| OPEN-7 | question 7 |
| OPEN-8 | question 8 |
| OPEN-9 | question 9 |
| STEP-1 | Has a card photo |
| STEP-2 | Upload the photo |
| STEP-3 | Recognize the text |
| STEP-4 | Page still open? |
| STEP-5 | Correct the text |
| STEP-6 | Print a clean card |
| STEP-7 | Card printed |
| STEP-8 | Away from the page |
| STEP-9 | Share the link |
| STEP-10 | Read and print |
| TASK-1 | Upload a card and get the text while doing something else |
| TASK-2 | Read and print a shared recipe |
