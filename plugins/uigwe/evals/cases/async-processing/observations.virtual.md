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
Seen: The shared page shows the recipe text and a print button. Printing gives one card with the text.
Evidence: shots/virtual/async-shared-print.png, logs/virtual/async-print.log
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): complies
Purpose (met | not met | unknown): met
Prediction (same | differs):
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

[Check 7] Experience "A relative reads and prints, and cannot edit": Open a shared link without signing in and check that no edit control appears
Item: TASK-2 experience LINE-5
User condition: UC-2
Input and data state: A shared link to a corrected recipe, opened without signing in
Seen: The shared page shows the text with no edit control. Opening the edit address with the link gives the read-only page.
Evidence: shots/virtual/async-shared-readonly.png
Source (implementation | user test): implementation
Trials: 1
Contract (complies | violates): complies
Purpose (met | not met | unknown): met
Prediction (same | differs): same
Corrected evidence level (derived | hypothesis | implementation | user test):
Corrected hypotheses:
Corrected basis:
Mismatch:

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

[Outside the scope 1]
Target (id of a held step or a proposal):
Feature not in the contract:
Seen:
Evidence:
Source (implementation | user test): implementation
Mismatch:

[Decided by the implementer 1]
What: The recipe text and its share token are kept in one table.
Area (library | storage structure | communication | file layout | wording | waiting | failure | retention | visibility | other): storage structure
Step: STEP-9
Mismatch:
