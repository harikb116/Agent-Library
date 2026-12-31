# Areas a stack must answer

Each area needs a record. One record can cover several, and "not needed, because ..." is an answer. `redesign.py check` uses the names in bold.

| Area | Look in the blueprint for | What usually separates the options |
|---|---|---|
| **shape** | steps in `workflows.md` that outlive a page, separate clients, `api` items | One deployable is right until parts need different scaling, release times or teams. The language the team knows outweighs a small technical lead. |
| **interface** | number of states for each screen, live progress, phone layouts, languages and scripts | Server-rendered pages suit forms and lists. A client-side app earns its cost with rich interaction or offline use. A second language for the interface means a second toolchain. |
| **data** | `reference/data-model.md`, files kept as evidence, search, expected volume | A relational database unless something rules it out. Prefer its built-in search and vectors to a separate service at small volumes. Decide where files live, and that backup covers both. |
| **background-work** | jobs, batches, "continues after closing", "once only", retries | A job table in the existing database covers most small systems. A broker is one more thing to operate. |
| **identity** | roles, account workflows, lockout rules, an existing sign-in system | Use the organisation's sign-in if there is one. Otherwise a maintained library, never home-made cryptography. Hosted identity sends people's data to another party. |
| **ai** | `reference/integrations.md`: what each AI step gets, must return, must never do | Which party may receive the data comes first, then quality on *your* material, then price. Keep the provider replaceable, demand structured output, and keep a small set of examples to test each model change against. Check withdrawal dates. |
| **hosting** | `reference/operations.md`, data location, who operates it | What the operator can restore alone at night. Containers on one server versus a managed platform is a question of who does the upkeep, and of monthly cost. |
| **quality** | scenarios (each needs a test), mocks, outside services to imitate | One test runner for each language, one browser test tool, stand-ins for outside services. All of it behind one command, the same locally and in CI. |
| **operations** | health checks, backup, limits, privacy decisions | Logs without private content, one place to see errors, a restore that has been tried. |

## Signs that a proposal is too big

- A service that no driver asks for, such as a cache, a broker, a gateway or an orchestrator "for later".
- Two languages where one would do.
- More than one place that holds the truth about the same thing.
- A part that nobody on the team could repair.
