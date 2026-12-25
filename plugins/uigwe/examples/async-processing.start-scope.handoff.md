# Implementation hand-off: Handwritten recipe converter

Contract version 9, contract hash `sha256:b29d17b0f68b1e305b99a401fbc595908e8fdc032489200e369c1e159d357a1b`. This document was made from that version of the contract. When the contract changes, make it again.

## Rules for the implementer

1. Do not build the steps listed under "Left out". They are handed over again once they are answered or confirmed.
2. Use the defaults shown on steps in scope. Implement the stated area again if a proposal changes.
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

Building can start on 1 of 10 steps. can be built now 0, build with proposals 1, build after an earlier step 1, needs an answer first 8. The text lists 10 steps in the service, 10 steps in all.

No single answer lets a step be built now. Question 10 touches the most steps (9).

## Scope to build now

### Upload a card and get the text while doing something else

Task "Upload a card and get the text while doing something else" is on hold. It needs the answer to question 1 before it can be finished. Build only the steps below for now.

#### Step "Has a card photo" (Uploader)

- **Build with the proposal, subject to change**
  - Proposal 7. One upload picker: The upload form uses the device file picker for one photo. It offers the camera if the operating system includes it.
    - What to implement again if it changes: Upload control and mobile picker checks
- Screens: The upload form uses the device file picker for one photo. It offers the camera if the operating system includes it.
- Rules:
  - Native file picker failure signals: The native picker handles recovery inside its own prompt. The standard file input exposes no separate native camera or file chooser failure event to the form.
    - Source: "For native file selection the standard signals either unchanged dismissal with cancel or an updated file selection with input and change. It specifies no separate event for a camera or file chooser failure inside the native prompt."
- Storage and processing: The upload form uses the device file picker for one photo. It offers the camera if the operating system includes it.
- Information passed: Card photo
- What the user is told: The upload form uses the device file picker for one photo. It offers the camera if the operating system includes it.

## Left out

- Step "Upload the photo": needs an answer first. question 10 (needs a choice, blocks the build): Who may see job status, the original photo and editable results. question 11 (needs a choice, blocks the build): What may the uploader do while the photo is transferring. question 17 (needs a choice, blocks the build): When does the form send the selected photo to the service. question 18 (needs a choice, blocks the build): Can the uploader restore an unsubmitted photo after leaving or reloading the form. question 19 (needs a choice, blocks the build): Who may open the photo form before any upload starts. proposal 1 (needs checking): Waiting screen. proposal 8 (needs checking): Upload receipt and retry. proposal 10 (needs checking): One job in the upload form. question 6 (needs planning): What does the upload page show right after the upload, and when the upload itself fails.
- Step "Recognize the text": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept, waits on question 1. earlier step "Upload the photo" (waits for that step): that step: needs an answer first. proposal 1 (needs checking): Waiting screen. proposal 3 (needs checking): Daily cleanup. proposal 6 (needs checking): Text message with a link. proposal 9 (needs checking): Recognition ownership and retry. proposal 10 (needs checking): One job in the upload form. proposal 11 (needs checking): Recipe text retention. assumption 2 (needs checking): Recognition usually finishes in about 90 seconds.
- Step "Page still open?": needs an answer first. question 7 (needs planning, blocks the build): When the text is ready, which page counts as still open: only the same tab, a page the user reloaded, or the page opened again on another device. earlier step "Recognize the text" (waits for that step): that step: needs an answer first.
- Step "Correct the text": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 8 (needs planning, blocks the build): When can the uploader share the link: at any time after correcting, or only after marking the recipe as finished. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Page still open?" (waits for that step): that step: needs an answer first. proposal 2 (needs checking): Photo next to the text. proposal 5 (needs checking): Delete button. proposal 6 (needs checking): Text message with a link. proposal 11 (needs checking): Recipe text retention. proposal 13 (needs checking): Print from the editor. question 4 (needs planning): How long is the recipe text kept.
- Step "Print a clean card": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept, waits on question 1. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Correct the text" (waits for that step): that step: needs an answer first. proposal 4 (needs checking): Display rules. proposal 6 (needs checking): Text message with a link. proposal 11 (needs checking): Recipe text retention. proposal 13 (needs checking): Print from the editor.
- Step "Card printed": build after an earlier step. earlier step "Print a clean card" (waits for that step): that step: needs an answer first. proposal 13 (needs checking): Print from the editor. question 9 (needs planning): What does the uploader see after printing the card, and can they print again or keep correcting.
- Step "Away from the page": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 12 (needs a choice, blocks the build): Where does the uploader learn that recognition failed after leaving the page. earlier step "Page still open?" (waits for that step): that step: needs an answer first. proposal 6 (needs checking): Text message with a link.
- Step "Share the link": needs an answer first. question 3 (needs a choice, blocks the build): How does an owner invite a relative to edit. earlier step "Correct the text" (waits for that step): that step: needs an answer first.
- Step "Read and print": needs an answer first. question 1 (needs planning, blocks the build): How does the user find the result after leaving the page. question 4 (needs planning): How long is the recipe text kept, waits on question 1. earlier step "Share the link" (waits for that step): that step: needs an answer first. earlier step "Recognize the text" (waits for that step): that step: needs an answer first. earlier step "Correct the text" (waits for that step): that step: needs an answer first. earlier step "Print a clean card" (waits for that step): that step: needs an answer first. proposal 4 (needs checking): Display rules. proposal 6 (needs checking): Text message with a link. proposal 11 (needs checking): Recipe text retention. proposal 12 (needs checking): Unavailable read link. proposal 13 (needs checking): Print from the editor.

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
- **Native file picker failure signals**: The native picker handles recovery inside its own prompt. The standard file input exposes no separate native camera or file chooser failure event to the form.
  - Source: "For native file selection the standard signals either unchanged dismissal with cancel or an updated file selection with input and change. It specifies no separate event for a camera or file chooser failure inside the native prompt."

## Proposals (not decided)

These defaults come from the agent. Apply the proposals listed on steps in scope and review them after the build.

- Proposal 1. Waiting screen: Once the upload is accepted, the waiting view shows 'Preparing text.' followed by 'You may leave this page.' The messages stay visible while recognition runs. The view shows no percentage or time estimate. (needs checking)
  - Why proposed: The source says the user may leave and gives an unverified typical duration of about 90 seconds. Giving a status and a next-action hint without estimating progress is a common waiting pattern.
  - What to implement again if it changes: Upload receipt, recognition waiting message and navigation checks
- Proposal 2. Photo next to the text: The edit screen shows the card photo next to the recognized text. (needs checking)
  - Why proposed: The source says the user corrects the text. Showing the photo beside it, so the user can compare, is the agent's proposal.
  - What to implement again if it changes: Photo panel and editor layout checks
- Proposal 3. Daily cleanup: A cleanup job runs once a day and deletes photos 30 days after upload. (needs checking)
  - Why proposed: The source fixes the 30 days, not how or how often the deletion runs.
  - What to implement again if it changes: Photo expiry schedule and deletion checks
- Proposal 4. Display rules: No source names colours or type sizes, so default display rules are used until the design studio sets them. (needs checking)
  - Why proposed: Neither the PRD nor the answers name design material.
  - What to implement again if it changes: Print and reader display rules
- Proposal 5. Delete button: The edit screen has a delete button that removes the recipe text and its photo together. (needs checking)
  - Why proposed: The answer to Q4 says the photo goes with the recipe. Where the user deletes a recipe is not in the source.
  - What to implement again if it changes: Delete action and photo cleanup checks
- Proposal 6. Text message with a link: When the text is ready, the service sends a text message with a link to the edit screen only if the user gave a phone number. (needs checking)
  - Why proposed: The answer suggests it in a comment after saying that no listed option fits. It is not one of the options, and no source says where the user gives a phone number or that the service sends text messages.
  - What to implement again if it changes: Result delivery, failure handling and edit-link behavior
- Proposal 7. One upload picker: The upload form uses the device file picker for one photo. It offers the camera if the operating system includes it. (needs checking)
  - Why proposed: One input meets the one-photo requirement and works with the browser's native choices.
  - What to implement again if it changes: Upload control and mobile picker checks
- Proposal 8. Upload receipt and retry: The upload form shows a preparing status after accepting a JPEG or PNG photo. It uses the upload service's configured request-size limit. On the same form it shows 'This photo is too large. Choose a smaller photo.' for excess size, 'Choose a JPEG or PNG photo.' for an unsupported format, and 'Upload failed. Choose the photo again to retry.' for a rejected request. When the service may have accepted the upload but the form did not receive a receipt, it shows 'We could not confirm your upload. The photo may still be processing. Choose a photo again to start a new upload.' For each error the form offers the photo picker. Resubmission starts a new job if accepted. (needs checking)
  - Why proposed: A deployment limit gives the service one rejection rule. The source gives no retry details. Cause-specific guidance and a fresh file selection on the same form are common ways to recover from a failed upload. The ambiguous outcome message makes a possible second job visible before resubmission.
  - What to implement again if it changes: File validation, upload status, error messages, picker and resubmission behavior
- Proposal 9. Recognition ownership and retry: The upload creates a queued job. The worker checks legibility and runs recognition. Each attempt has a configurable deadline measured from the start of recognition, initially twice the PRD's typical 90 seconds. If recognition times out or the worker reports a temporary error, the service reports that recognition did not finish and offers a retry of the same job while the photo is still available. It also offers a clearer-photo upload. When the photo is unreadable, the service says so at once, deletes the photo and asks for a clearer one. Existing photo deletion rules apply during a retry. (needs checking)
  - Why proposed: Separating upload from recognition keeps the upload response independent of recognition time. A configurable deadline and a retry for temporary failures are common job-processing defaults. The initial deadline is twice the PRD's unverified typical duration and is a proposal for testing. The answer already requires immediate deletion of an unreadable photo.
  - What to implement again if it changes: Job deadlines, failure classification, photo reuse and recovery controls
- Proposal 10. One job in the upload form: The uploader may select a different photo after an upload error or after returning to the upload page through the service's upload navigation. The waiting view stays with the current job and has no new-upload button. Returning to the upload page opens a fresh form while the previous job continues. (needs checking)
  - Why proposed: The source specifies one photo and allows recognition to continue when the user leaves. It does not name a new-upload control. Reusing the upload page as the entry point for a new form is a common navigation pattern.
  - What to implement again if it changes: Waiting controls, upload navigation and new-form isolation
- Proposal 11. Recipe text retention: The service keeps recipe text until the owner deletes the recipe. When the original photo expires, an authorized owner can still open the text, and the editor shows 'The original photo is no longer available.' in the photo area. Deleting the recipe also deletes its photo if the photo is still stored. (needs checking)
  - Why proposed: The source sets a separate photo lifetime and allows saving recipes for later reading. It sets no text expiry. Keeping the saved text until deletion and showing when a related attachment is gone are common defaults.
  - What to implement again if it changes: Recipe cleanup, deletion behavior, and editor and link checks after photo expiry
- Proposal 12. Unavailable read link: The service shows an unavailable-recipe page for an invalid, deleted or revoked link without exposing the recipe title. (needs checking)
  - Why proposed: A single response gives link readers a clear result without disclosing data from an inaccessible recipe.
  - What to implement again if it changes: Reader error screen and link validation checks
- Proposal 13. Print from the editor: The editor saves edits before printing. It opens the browser print dialog and stays open so the user can print again or continue editing. (needs checking)
  - Why proposed: The browser cannot verify that a physical card printed. The editor remains useful if printing is canceled.
  - What to implement again if it changes: Editor save, print action and return to editing checks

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
Contract version: 9
Step:
What has to be decided:
Where I looked in this document:
Meanwhile: that step is not built
```

## Decided by the implementer

List what you decided under "What the implementer may decide", one line each.

```
[Decided by the implementer]
Contract version: 9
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
| DEC-14 | Proposal 7 |
| DEC-15 | Proposal 8 |
| DEC-16 | Proposal 9 |
| DEC-17 | Proposal 10 |
| DEC-18 | Proposal 11 |
| DEC-19 | Proposal 12 |
| DEC-20 | Proposal 13 |
| DEC-21 | Native file picker failure signals |
| HYP-1 | Assumption 1 |
| HYP-2 | Assumption 2 |
| OPEN-1 | question 1 |
| OPEN-3 | question 3 |
| OPEN-4 | question 4 |
| OPEN-6 | question 6 |
| OPEN-7 | question 7 |
| OPEN-8 | question 8 |
| OPEN-9 | question 9 |
| OPEN-10 | question 10 |
| OPEN-11 | question 11 |
| OPEN-12 | question 12 |
| OPEN-17 | question 17 |
| OPEN-18 | question 18 |
| OPEN-19 | question 19 |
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
