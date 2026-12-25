# PRD: Handwritten Recipe Converter

## Background

Families keep handwritten recipe cards. We want a web service that turns a photo of a card into typed text that people can edit and print.

## Users

- Family members who upload card photos.
- Relatives who only receive a shared link to read a finished recipe.

## How it works

- The user uploads one photo of a recipe card.
- Text recognition runs in the background and usually takes about 90 seconds.
- When the text is ready, the user can correct it and print a clean card.
- The user can leave the page while the text is being prepared.

## Rules

- Photos are deleted 30 days after upload.
- Recognition must reach 95% accuracy.
- Anyone with the shared link can read the finished recipe.
