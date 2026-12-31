---
name: adr
description: Records an architecture or product decision as an ADR (architecture decision record) while an app is being developed, and keeps the set consistent - numbering, index, superseding old decisions. Use when the user asks for an ADR or to write down a decision, and during development whenever a new dependency, service, data store, API contract, security rule or departure from an existing record is about to be introduced, or when someone asks why something was built the way it is.
argument-hint: "[the decision, or a question about an earlier one]"
---

# Decision records

Code shows what was built. A record says why, and what was rejected, so that a later developer or coding agent does
not undo it by accident or argue it again. Records are in `docs/decisions/`. If the project already keeps them
elsewhere (`docs/adr/`, `doc/adr/`), use its folder and its format instead of the one below.

```bash
A="${CLAUDE_SKILL_DIR}/scripts/adr.py"
python3 "$A" new "PDF pages are rendered on the server"     # creates the next number from a template
python3 "$A" new "..." --supersedes ADR-004                 # also links it to the old one
python3 "$A" accept ADR-014 --by "user"                     # after the person agreed; retires what it supersedes
python3 "$A" check                                          # structure, links between records; writes the index
```

Run it in the project root, or add `--project PATH`.

## When a record is worth it

Write one when somebody could reasonably ask "why not the other way?" **and** changing it later would cost more than an
afternoon: a dependency or service, where data lives, an interface others rely on, who may do what, what leaves the
system, a limit that people will feel, something deliberately not built.

Do not write one for what the code says itself, a style that the linter enforces, a bug fix, or a choice with no real
alternative. Too many records hide the important ones. If a detail only matters to one OpenSpec change, that change's
`design.md` is its home.

## Steps

1. **Look first.** Read the index and any record on the same subject. If the new idea contradicts an accepted one, say so to the user
   before anything is built on it.
2. **Get the facts** from the code, the specs, the measurement or the discussion that raised the question. Look up
   versions, licences, prices and limits, and note the link and date. Do not invent options that nobody would choose, or reasons after the fact: if a
   decision was made long ago and its reason is unknown, write "reason not known".
3. **Create and fill it in**, under a page:
   - *Need*: what forces a decision, with the requirement or measurement
   - *Options*: a table with what speaks for and against each, the present state included
   - *Decision*: what will be done, in one or two sentences, then the reason
   - *Consequences*: what gets harder, what must now be done, and when to look at it again
   - *Sources*: links with the date read, if facts came from outside
4. **Ask for agreement.** It stays `proposed` until a person agrees. Give them your recommendation and the
   strongest argument against it. Then `accept` with who decided. If they had already decided and told you, accept it at once.
5. **Follow through.** Name the record where the choice takes effect: the change's `design.md`, and a short comment in the code only where a
   reader would otherwise "fix" it. If the decision alters the stack or a daily rule, update the project guide (`CLAUDE.md` or `AGENTS.md`). If it alters what people can observe, the spec
   changes too, through an OpenSpec change.
6. Run `check`.

## Changing a decision

An accepted record is history. Correct a typo or a dead link, but do not rewrite its decision. Create a new one
with `--supersedes`; the old one is marked when the new one is accepted, and stays in the folder.

## Header fields

`id`, `title`, `status` (`proposed`, `accepted`, `deferred`, `superseded`), `decided_by`, `date` (of the present status). Optional: `change` (the
OpenSpec change it arose in), `supersedes`, `superseded_by`, `decide_before` (for `deferred`: the change that needs the answer).
Projects made from a blueprint also use `areas`, `blueprint` and `drops`. Leave those as they are; when a requirement of the original app goes
away or gets a new name, add `drops: capability/Requirement name`.
