# Backend checklist

Servers, jobs, libraries and database changes, in any language. First find out from the code how this project does input checks, permissions,
transactions and errors, then look for where the change departs from that.

**Who may do this**
- Is every new entry point (route, job, queue consumer, admin command) behind the same sign-in and permission check as its neighbours?
- Is an id from the request checked against its owner or tenant, for reading as well as writing?
- Can a caller set a field that they should not, such as a role, a price, an owner?

**What comes in**
- Does outside input reach SQL, a shell, a file path, a template, a deserialiser or an address that the server fetches?
- What about missing, empty, huge, negative, duplicate and wrongly typed values?
- Are page sizes, uploads and loops over input limited?

**Data**
- Two requests at once: is there a check followed by a write that someone can get between? Would a constraint or lock settle it?
- If step two of three fails, what is left behind? Is an outside call made inside an open transaction?
- Are money, time zones, rounding and text encoding handled as in the rest of the project?
- Is "today" worked out in the time zone of the person or place that it is about?
- Does a loop run a query for each row? Does a new filter, join or cascading delete on a table that will grow have an index? Some databases do not create one for a foreign key, or need another kind for lists.

**Migrations**
- Does the old version of the code still work while the new schema is there, and the other way round? Most releases have both for a while.
- Does it lock or rewrite a large table, or add a required column without a value for existing rows?
- Does it delete or convert data? Can that be undone, and does the stated way back really work?

**Calls to others**
- Is there a timeout? Does a retry repeat something that must happen once, such as a payment or an email?
- What does the user see when the other side is slow, down, or answers with something unexpected?
- Can the same event arrive twice? Is it recognised by something that stays the same, such as an id from the sender?
- Is "sent" told apart from "arrived", where the other side may never answer?
- Is the check of certificates switched off, even for one host?
- Are failures swallowed, or reported as success? Does a helper return nothing instead of failing, and do its callers look? Is anything left running or open on the error path?

**What others rely on**
- Was a field, status, default, error or order changed that existing clients read? Who are they, in this repository and outside?
- Do logs, errors or responses now contain passwords, tokens or personal data?

**Dependencies and settings**
- Is each new package needed, maintained and spelled right? Did the lock file change with it, and only for it?
- Does a new setting have a safe default, and does the service fail clearly without it?
