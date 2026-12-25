# Native file picker evidence

Source [WHATWG HTML, Show the picker, if applicable](https://html.spec.whatwg.org/multipage/input.html#show-the-picker,-if-applicable).

For native file selection the standard signals either unchanged dismissal with cancel or an updated file selection with input and change. It specifies no separate event for a camera or file chooser failure inside the native prompt.

The browser can treat a Cancel button as dismissal with no change or as a new empty selection. An app that needs a consistent result must define its own selected-photo behavior separately.
