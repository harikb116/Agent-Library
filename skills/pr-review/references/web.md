# Web checklist

Pages and components in any framework. Look up the framework and its major version in the manifest before you judge: rules about effects, server
components, caching and routing differ between versions. Check what you are not sure of in the installed version's own types or docs.

**What the person sees**
- For each thing that loads: what shows while waiting, when there is nothing, when it fails, and when it is slow? Can they try again?
- Double click, back button, reload, opening the address directly, two tabs, a session that has ended: does the page still tell the truth?
- Is text or input lost when something fails?

**State**
- Can an older answer arrive after a newer one and replace it?
- Are timers, listeners, subscriptions and requests stopped when the component goes away?
- Is the same fact kept in two places that can disagree? Is a cache cleared after a change, and when another person signs in?
- Is something that should live long, such as a client, a cache or a connection, created again on each render?
- Does a cached request also change state on the side? That part does not run when the answer comes from the cache.
- Is a warning about effects or hooks switched off for a whole file instead of one line with a reason?
- Do list keys stay with their items when the list is sorted or filtered?
- With server rendering: is the first render the same on both sides, and does one visitor's data stay out of the next one's page?

**Security**
- Is text from people or the server put in as HTML, a link address, a style or a script?
- Is a permission only hidden in the page, while the server would allow it?
- Do secrets end up in the bundle? Anything in a public setting is public.
- Are tokens or personal data put in addresses, logs, analytics or local storage?
- Do redirects accept an address from outside?

**Everyone can use it**
- Does each control work with the keyboard, show where the focus is, and have a name that a screen reader can say? Is a clickable `div` really a button?
- Do dialogs take the focus and give it back? Are errors tied to their field and announced?
- Is colour the only difference between two states? Is contrast enough?
- Narrow window, long words, 200% zoom, right-to-left if the app supports it: does anything overlap or disappear?

**Contract and weight**
- Do address, method, field names and error handling match the server code, if it is in this repository? Otherwise list it as not checked.
- Does a large library come in for something small, or get loaded on every page?
- Are new texts translated the way the others are?
