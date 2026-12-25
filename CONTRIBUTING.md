# Contributing

Use made-up services only. Never include a real plan, a real answer or a real person's words. Add a regression test for each behavior change and run `python3 -m unittest discover -s tests -v` from the project root. The suite needs Python 3.9 or newer. The tests of the inline page script also need Node and are skipped without it.

When a change alters a page, draw the files in `plugins/uigwe/examples` again, since the tests compare them with a fresh drawing. The case `side-dish-preorder-ko` stays unseen: do not quote it in the documents, the scripts or the examples. When you propose a new check, describe the plan that slipped through without it. Update both guides.
