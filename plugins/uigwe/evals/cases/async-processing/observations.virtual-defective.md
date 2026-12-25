Uigwe observation record
Made-up observation material (evaluation case). Not a record of a real build.
Service: Handwritten recipe converter
Contract version: 6
Contract hash: sha256:2ecd8f602478d35904c1294ba1ccbd2b8b6d367231ae8ec8425fdfd9acadfd43
Hand-off hash: sha256:5129b2c2948236b8774954c806e9a7864854001f6d15dc6f9dee8fb61452efc2
How to fill in: for each check write in "Seen" what the screen and the result showed, in one or two sentences, and in "Evidence" the file names of captures, logs or test output, separated by commas. A check whose "Seen" is empty stays not observed. In a closed field write one of the words in brackets. Feelings, satisfaction and worry are written only when the source is a user test. Do not change the [ ] lines and the "Item" lines.

[Check 1] Reaches the done state "Recognized text open on the edit screen": Recognition finishes and the open page switches to the edit screen
Item: TASK-1 done ST-4
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates):
Purpose (met | not met | unknown):
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 2] After the failure "Recognition failed": Upload a clearer photo
Item: TASK-1 failure ST-5
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates):
Purpose (met | not met | unknown):
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 3] Experience "After closing the page, no way back to the text": Close the page during recognition and try to reach the text again
Item: TASK-1 experience LINE-1
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates):
Purpose (met | not met | unknown):
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 4] Experience "After a failure, the uploader sends a clearer photo": Upload a blurred photo and check the message, the button and that the photo is gone
Item: TASK-1 experience LINE-2
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates):
Purpose (met | not met | unknown):
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 5] Experience "The open page switches to the edit screen": Time recognition on sample cards (HYP-2)
Item: TASK-1 experience LINE-3
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates):
Purpose (met | not met | unknown):
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 6] Reaches the done state "Recipe printed": Opens the link and prints
Item: TASK-2 done ST-7
User condition: UC-2
Input and data state: A shared link to a corrected recipe, opened without signing in
Seen: Printing gives two pages: the text on the first and the photo on the second.
Evidence: shots/virtual/async-print-two-pages.png
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): violates
Purpose (met | not met | unknown): not met
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch: MIS-3

[Check 7] Experience "A relative reads and prints, and cannot edit": Open a shared link without signing in and check that no edit control appears
Item: TASK-2 experience LINE-5
User condition: UC-2
Input and data state: A shared link to a corrected recipe, opened without signing in
Seen: The relative can read and print, but the shared page does not say who shared the recipe or when it was last corrected, so the relative cannot tell whether it is the latest text.
Evidence: shots/virtual/async-shared-readonly.png
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): complies
Purpose (met | not met | unknown): not met
Prediction (same | differs): same
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch: MIS-4

[Prediction 8] A first-time uploader sends a photo. The page says the text is being prepared and that they may leave. No progress is shown.
Item: - prediction XP-1
User condition: UC-1
Input and data state:
Seen:
Evidence:
Source (implementation | user test): implementation
Trials: 1
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 9] Experience "A relative reads and prints, and cannot edit": Open a shared link on a phone
Item: TASK-2 experience LINE-5
User condition: UC-2
Input and data state: The same link opened on a phone
Seen: On a phone the print button opens the phone's share sheet, not a print dialog. The relative reaches printing only through it.
Evidence: shots/virtual/async-phone-share-sheet.png
Source (implementation | user test): implementation
Trials: 2
Contract (complies | violates): complies
Purpose (met | not met | unknown): unknown
Prediction (same | differs): differs
Corrected evidence level (derived | hypothesis | implementation | user test): implementation
Corrected basis: The prediction assumed a print dialog on every device; on a phone printing goes through the share sheet. Now an implementation observation.

[Check 10] Reaches the done state "Recipe printed": Opens the link and prints
Item: TASK-2 done ST-7
User condition: UC-2
Input and data state: The same link
Seen: The relative printed the card and seemed relieved that it was easy.
Evidence: shots/virtual/async-shared-print.png
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): complies
Purpose (met | not met | unknown): met

[Check 11] Experience "A relative reads and prints, and cannot edit": Open a shared link without signing in and check that no edit control appears
Item: TASK-2 experience LINE-5
User condition: UC-2
Input and data state: The same link, a second time
Seen: The page again showed no edit control.
Evidence:
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): complies
Purpose (met | not met | unknown): unknown

[Outside the scope 1]
Target (id of a held step or a proposal): DEC-12
Feature not in the contract:
Seen: After uploading, the page asks for a phone number and sends a text message with the link.
Evidence: shots/virtual/async-sms-field.png
Source (implementation | user test): implementation
Mismatch: MIS-5

[Decided by the implementer 1]
What: The recipe text and its share token are kept in one table.
Area (library | storage structure | communication | file layout | wording | waiting | failure | retention | visibility | other): storage structure
Step: STEP-9
Mismatch:
