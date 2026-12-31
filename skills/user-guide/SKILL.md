---
name: user-guide
description: Writes and updates user guides in docs/guides/ - how to use a feature, the whole app, or a tool such as a command or script - as tested step-by-step instructions for a named audience. Use when the user asks for a user guide, how-to, manual, help page or getting-started instructions for the app or its tools, and after a feature is built or changed, so that its guide matches what people see.
argument-hint: "[feature, app or tool] [audience]"
---

# User guides

A guide helps one kind of reader finish one task without asking anybody. Guides are in `docs/guides/`; if the project already
keeps them elsewhere, use that folder with `--dir`. They describe what works now, never what is planned.

```bash
G="${CLAUDE_SKILL_DIR}/scripts/guides.py"
python3 "$G" check                              # what is missing, outdated or broken; writes the index
python3 "$G" checked docs/guides/add-letters.md # after you followed the guide yourself
```

Run it in the project root, or add `--project PATH`.

## 1. Decide what the guide is

- **Reader**: staff, administrator, operator, or developer. One guide, one reader: an operator's backup steps do not belong in a page for staff.
- **Task**: name it as the reader would: "Add letters", not "Letter intake module".
- **Kind**: *getting started* (from nothing to the first useful result), *how-to* (one task; most guides are this), or *tool* (what a
  command does, its options, examples and what its messages mean).

Run `check` first and update an existing guide rather than write a second one on the same task. Several related features used in one go make one guide.
If the user asks for a guide to the whole app, write one short getting-started guide for each kind of reader, and a how-to for each main task.

## 2. Find out what really happens

Sources, best first: the running app or tool, its specs in `openspec/specs/`, its screens and texts, `--help`, workflows, decision records.

**Do the task yourself** while writing, with invented data in a local or test installation. Take button names and messages
from the screen, letter for letter. Go through at least one thing that goes wrong. Do not use production, real accounts, or private records, and
do not send messages or call paid services for the sake of a guide.

If you cannot run it, write from the specs and the code, tell the user so, and do not mark the guide as checked. If the app differs from its spec, that is a finding to report, not something to
smooth over in the guide.

## 3. Write

```markdown
---
title: Add letters
reader: staff
covers: letter-intake/Choose files or a folder; letter-intake/A batch ends with a report
---

# Add letters

Add photos or Word files so that you can ask questions about them. You need to be signed in.

1. Open **Add letters** and choose the files.
2. To make one letter from several photos, select them and press **Join**.
3. Press **Read letters**. You can close the page; reading continues.

When reading is done, a report shows what was added.

![Report with two letters added and one failed](images/add-letters-report.png)

## If something goes wrong

| You see | What to do |
|---|---|
| "HEIC photos cannot be read." | Save the photo as JPG and add it again. |
```

- Start with what the reader gets and what they need first. Then the steps, one action each, starting with a verb. Say what they should see where they might be unsure.
- Use the words on the screen and the reader's own. No component names, no internals, no praise of the product.
- Warn **before** the step that deletes, sends, costs money or cannot be undone.
- Put real messages and their remedy under "If something goes wrong". Leave the section out if there is nothing to say.
- Keep to about a page. Link to another guide instead of repeating it.
- Write in the language of the readers. If the interface has several languages, ask which ones are needed.
- For a tool: give a command that works when pasted, its output in short, then the options people need. Point to `--help` for the rest.

**Pictures** only where words are not enough, usually one or two for each guide. Take them from the running app with invented data, crop to
the relevant part, save as `docs/guides/images/<guide>-<what>.png` and give each a description. Without a way to take one, leave it out; do not present a mock as the app.

**`covers`** lists the requirements the guide explains, as `capability/Requirement name`, separated by `;`. The script uses it to find guides that
need another look after a requirement changed. Leave it empty if the project has no OpenSpec specs, or for a tool that has none.

## 4. Follow it once more, then mark it

Go through the finished text as the reader, doing exactly what it says and nothing it leaves out. Correct it, then run `checked` for it, and `check`
for the whole set. Tell the user what you tried and what you could not.

## After a change to the app

`check` lists guides whose requirements changed since they were last checked. For each: follow it in the new version, correct text and
pictures, and mark it again. Marking without following it defeats the purpose. A feature that is gone takes its guide with it; search the other guides for links and mentions. A change
that nobody using the app can notice needs no guide.
