---
name: blueprint-inventory
description: Builds a traceable inventory of what an existing app does for people - workflows, screens, actions, business rules, roles, statuses, information kept, outside services - with source lines, plus end-to-end workflow descriptions and a list of open decisions. Use as the first step of reverse-engineering an app or MVP, before extracting UI mocks or OpenSpec specs, to document an app's workflows, or to check whether a blueprint bundle covers its source.
---

# Blueprint inventory

Rewrites rarely lose the main features. They lose the branch nobody mentioned: what happens to the good
photos when one in the batch is bad, or that a person's correction is never overwritten. The inventory
gives each such fact an ID, so that a script can prove it reached the bundle.

`OUT` below is the bundle folder and `SRC` the app folder.

**What counts:** something a user, an operator or a connected system would notice if a rebuild did it
differently, or that the business would object to. How the code achieves it does not count. Read the
code closely to find the rules, then write them down without the code.

## 1. Scan

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/scan.py" SRC --out OUT/scan.json
```

This lists candidates by pattern: routes, tables, settings, controls, messages, raised errors, jobs,
limits, tests. It is a safety net and not the inventory. It knows nothing about meaning, and unfamiliar
frameworks slip past it. Every candidate must end up either behind an inventory item or in `ignored`
with a reason, so nothing disappears without someone having looked at it.

## 2. Read

Read all first-party source, including tests and the README. For each part ask what it does for someone.
Look for what lives between the lines:

- who starts each piece of work, what they need first, and what they have at the end
- every branch: refusals, partial success, cancelling, doing it twice, two people at once
- statuses: every one, what moves it, who sees it, what happens after a failure or a restart
- who may do what, and whether that is really enforced or only hidden in the UI
- policy numbers: limits, expiry, attempts allowed, minimum lengths
- which value wins when two sources disagree, and what is never overwritten
- what people see on success and on each failure
- consequences elsewhere: what else is deleted, updated, recorded or sent
- language, script, dates and time zones, as people meet them
- AI steps: what goes in, what must come out, what it must refuse or never invent, what a person checks
- comments that explain *why*; they are often the only record of a business reason
- for a client and server in the same repo: things one side offers that the other never uses

If you find no failure handling, record that there is none. Do not describe what usually happens.

## 3. Write `OUT/inventory.json`

```json
{
  "app": {"name": "Letter Search", "summary": "...", "commit": "abc123 or null",
          "original_stack": ["FastAPI", "Postgres"], "ran_app": false},
  "items": [
    {"id": "RULE-007", "kind": "rule", "title": "Sign-in lockout",
     "detail": "After 8 failures within 15 minutes for the same email and place, sign-in is refused for up to 15 minutes, even with the right password. A success clears the count.",
     "sources": ["app/main.py:64-72"], "evidence": "code",
     "covered_by": ["spec:sign-in#Repeated failures are blocked"]}
  ],
  "ignored": [
    {"source": "app/textutil.py", "candidate_kinds": ["limit", "error"], "reason": "how text is split and matched; the effect is RULE-021"}
  ]
}
```

| kind | what | must be covered by |
|---|---|---|
| `workflow` | a piece of work from trigger to result, across screens and background steps | workflows.md (`ref`) and spec |
| `screen`, `state` | a view; one condition of it (empty, loading, error, role, dialog, narrow) | mock |
| `action` | something a person can do in the UI | mock and spec |
| `rule`, `role`, `job` | business rule or limit; permission; work the system does by itself | spec |
| `integration` | outside service: its purpose and what happens without it | spec and ref |
| `api` | an interface that **other systems** call; not the app's own frontend calls | spec and ref |
| `entity` | information the app keeps | ref |
| `operation` | what an operator can set, must provide or has to look after | ref |
| `asset` | logo, icon, font or translation that the new app needs | ref |
| `defect` | something broken that the new app should not repeat | an entry in decisions.md (`dec`) |

- `evidence`: `code`, `observed` (seen running), `docs`, or `inferred`. Be honest: a reader trusts
  `inferred` less, and should.
- One fact per item. "Handles upload" is not an item; the size limit, the accepted formats and what
  happens to a mixed batch are three.
- Write `detail` in the words of the people who use the app, with real numbers. If it needs a function
  name or a column name to make sense, it describes the mechanism; find the effect.
- The app's own endpoints are usually not items. The `action` they serve is, and it cites their lines.
- Source ranges are tight. The checker ignores ranges over 80 lines when it matches scan results, because
  a range covering the whole file proves nothing.
- Fill in `covered_by` as you write the other documents: `spec:<capability>#<exact requirement name>`,
  `mock:<file in ui/mocks>`, `ref:<path in bundle>` or `ref:<path>#<heading>`, `dec:DEC-007`.
- `ignored` holds scan candidates that are noise or pure mechanism. It may name a line, a range or a file;
  with a whole file, name the `candidate_kinds` too. If a mechanism has an effect that matters, name the
  item that records it. These reasons end up in `coverage.md`, where a person can disagree with them.

A limit that is a technical choice but visible to people, such as "at most 8 sources", is a rule. Say that
the number may change.

When you update an older bundle, item kinds it used that are not in the table (`algorithm`, `prompt`,
`config`, `ops`) become a `rule` or `operation` if they have an effect that counts, and otherwise go to
`ignored`. Do not reuse the ID of an item you removed.

For more than about 60 items, write the JSON with a short script, or in one file per area that you then
merge, so that one slip does not cost the whole file.

## 4. Write `OUT/workflows.md`

This is the heart of the blueprint, and what most readers open first. Write one section for each
workflow, in the order people meet them, including the work the system does alone. Typically 4 to 12.
Start the file with a table of roles and the workflows each takes part in.

````markdown
## Get letters into the system

**Who:** any staff member. **Starts when:** they have photographed letters. **Ends with:** letters that can be searched.

```mermaid
flowchart TD
  A[Choose or drop photos] --> B{Any usable?}
  B -- no --> C[Nothing saved, reasons shown]
  B -- yes --> D[Letters queued, bad photos listed]
  D --> E[System reads each letter] --> F{Readable?}
  F -- yes --> G[Ready: searchable]
  F -- "no, 3 times" --> H[Failed: reason shown, can be retried]
```

1. The person drops photos and says whether they are pages of one letter. `mock:letters--list.html`
2. The system keeps the usable photos and lists the others with reasons. `spec:letter-intake#Good photos survive bad ones`
3. ...

**When things go wrong**
- One photo is unreadable: the rest are still saved.
- The service restarts while reading: the letter is read again and nothing is lost.

**Rules that apply:** `spec:letter-intake#Size limit`, ...
````

Follow it from the person's intention to their result, across every screen and background step, and say
where a person waits and how they learn that something finished. Where something has statuses, add a
`stateDiagram-v2` with what triggers each change. The checker verifies every `spec:` and `mock:`
reference in the file, so add them once those files exist.

## 5. Write the reference notes

In `OUT/reference/`, short and in plain words. Skip one that has nothing to say.

- `data-model.md`: the things the app keeps, what each piece of information means, which are required, how
  they relate, how long they live, and what goes when something is deleted. No types, indexes or DDL.
- `integrations.md`: each outside service, why it is needed, what information goes to it and comes back,
  what happens when it is slow, wrong or down, and concerns about privacy and cost. For AI steps: the
  job, the input, the output expected, and the rules it must obey.
- `operations.md`: what an operator must provide and can choose, with the original's values where they
  express a policy; first start; backup; known limits of scale.
- `api.md`: only if other systems call this app. Then be exact, because they depend on it.
- `assets/`: copies of logos, icons, fonts and translations that the new app needs.

## 6. Write `OUT/decisions.md`

```markdown
## DEC-004 Any member can edit any letter
- **Today:** signing in is the only condition (`app/main.py:190`)
- **Concern:** no record of who changed what
- **Options:** keep / record changes / restrict to the uploader
- **Recommendation:** keep, and record changes
- **Needs a person:** yes
- **Handled in:** harden-change-history, or "not planned"
```

Cover defects, code and docs that disagree, MVP shortcuts and unclear intent. Say what each means for the
people using the app. Every entry needs evidence from this source; a generic production checklist is
noise. Defects in mechanisms that a rebuild will replace anyway deserve one line on the outcome to protect.

## Checking a bundle

```bash
python3 "${CLAUDE_SKILL_DIR}/scripts/check.py" --source SRC --bundle OUT
```

It writes `coverage.md` and `traceability.md` (the source lines behind each requirement), and exits 1 on
errors. It checks that every item is covered in the way its kind needs, every reference resolves, every
scan candidate is accounted for, every requirement and mock traces back to the source, no source code was
copied, no secret leaked, and the specs validate. It warns where a spec reads like implementation.
