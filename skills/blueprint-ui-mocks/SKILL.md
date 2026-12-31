---
name: blueprint-ui-mocks
description: Extracts faithful, self-contained HTML mocks of every screen and state in an existing app, with design tokens, interaction notes and a browsable gallery. Use when the user wants UI mocks, mockups, screens or a design reference extracted from a codebase or running app, or needs to recreate or port an existing interface.
---

# Blueprint UI mocks

The mocks record the interface as it is; they are not a redesign. Someone should be able to put a
mock beside the real app and find no difference. Improvements go in `decisions.md`.

If `OUT/inventory.json` exists, take screens, states and actions from it and add any you find here.
If it does not (this skill was used alone), list the screens and states first.

## 1. List the states before drawing

Lost detail in a UI is nearly always a lost *state*. For each screen, go through: default with data,
empty, loading or in progress, partial, each error, validation, success message, each role, each
dialog, expanded and collapsed, long text, disabled controls, narrow width. Keep the ones the code can
really produce, and find them in its conditionals. Give each state that looks different its own mock.
States that differ only in one line of text can share a mock, with the texts listed in `screens.md`.

## 2. Choose the most faithful method available

1. **Render the real frontend with fake data.** Best when the UI is HTML, CSS and JS that can run
   without its backend. Work on a copy in a temporary folder. Replace the network layer with a stub that
   returns invented fixtures, drive the page into each state, and save the rendered DOM. The real CSS
   and real markup come along for free.
2. **Run the app** in development mode with throwaway data and capture the DOM and computed styles.
   Only do this if it starts without real credentials, paid APIs or an existing database.
3. **Rebuild from source** when it will not run, or for native, desktop and server-driven UIs such as
   Streamlit. Read the templates, components and theme, and reproduce the framework's default look.

For methods 1 and 2 you need a browser tool. Load the available browser tools through ToolSearch if
they are deferred. With no browser, use method 3 and record `"evidence": "code"`, never `observed`.

To save rendered pages, serve the working copy with the bundled tool, in the background:

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/capture.py" <working copy> OUT/ui/mocks --port 8790
```

Drive the page into a state, then run `await import('/__capture.js').then(m => m.save('ask--answer'))`
in it. This keeps form values, inlines styles and images, removes scripts and pins modal dialogs in
place, all of which plain `outerHTML` gets wrong. Read the `notes` it returns: they list what it could
not save. Load the network stub before the app's own script, and let requests to `/__` paths and
`data:` URLs through. Stop the server when you finish. For an app with its own dev server (method 2),
serve its production build this way if it has one; otherwise do the same steps by hand.

## 3. Write the mocks

`OUT/ui/mocks/<screen>--<state>.html`, where each file:

- opens from disk with no server, network, framework or external font. Put images inline as data URIs
- uses the app's exact text in its original language, including typos, placeholders and tooltips
- keeps the real structure, labels, roles and tab order, because accessibility is part of the UI
- uses invented sample data that is realistic in length and script, never real records
- shows its state without needing clicks

If the app has a stylesheet, keep its rules as they are. `OUT/ui/tokens.css` holds the design tokens as
custom properties: colours, type scale and font stacks, spacing, radii, shadows, breakpoints. Use the
app's own names where they exist. Record values as used, and list near-duplicates in `decisions.md`
rather than merging them.

## 4. Describe what a picture cannot show

`OUT/ui/screens.md`, for each screen: its purpose, how people reach and leave it, and which roles see
it. For each control: what it does for the person, the confirmation text, what is disabled
meanwhile, and what happens on success and failure. Also what updates by itself, keyboard behaviour, focus,
sorting, formatting of dates and numbers, what survives a reload, and behaviour at each breakpoint.

## 5. Build the gallery

Write `OUT/ui/screens.json`:

```json
{"app": "Letter Search", "screens": [
  {"id": "ask", "title": "Ask", "route": "/ (Ask tab)", "roles": ["member", "admin"],
   "states": [{"name": "Answer with sources", "file": "ask--answer.html",
               "trigger": "submit a question that has matches", "width": 1200, "items": ["SCR-001"]}]}]}
```

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/gallery.py" OUT/ui
```

It writes `ui/index.html`, and fails if a mock is missing or not listed. If the narrow layout comes from
CSS alone, list the same file again as another state with a smaller `width` instead of copying it.

## 6. Look at them

Open the mocks in a browser and compare them with the real rendering or the source: unstyled parts,
missing glyphs, overflow, a dialog that is not visible, the narrow layout. If files on disk cannot be
opened, serve the `ui` folder locally and stop that server afterwards. If you could not view them, say
so in the final report. Then add `mock:<file>` to `covered_by` for the matching inventory items.
