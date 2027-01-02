# Mobile checklist

Native and cross-platform apps. What is special here: an installed version cannot be recalled, and old versions keep calling the server for months.

**The app's life**
- What happens when it goes to the background in the middle of this, is stopped by the system, or is opened again from a notification or link?
- Turning the device, a split screen, a changed text size: is input kept?
- Are listeners, timers, players, sensors and location stopped when the screen closes?
- Is long work kept off the thread that draws, and are long lists built only as far as they are seen?

**Network**
- No connection, a connection that drops halfway, a captive portal: does the person learn what happened, and is their work kept?
- Are only those requests repeated that may be, with a limit and a growing pause?
- Is something sent twice when the app retries or is reopened?
- Does the server still serve the versions people have installed? Does this version cope with fields it does not know?

**Both systems**
- If the code is shared: does it behave on iOS and Android, including the back gesture or button, the keyboard over a field, notches and permissions?
- Is a system feature used that the lowest supported version lacks?
- Was a native dependency added? Then the other platform's setup, the minimum version and the release build all need a look. An update over the air cannot bring native code.

**Permissions and privacy**
- Is each new permission needed, asked for at the moment of use, and explained? What works when it is refused, or withdrawn later?
- Do the store declarations and privacy files match what is now collected?

**Security**
- Are tokens in the system's secure storage, and gone after signing out? Are caches and notifications of the previous person gone too?
- Is anything secret compiled into the app? Whoever installs it can read it.
- Are links and messages from other apps checked before acting on them? Do web views load only what they should?
- Was transport security switched off, even "for testing"?

**Upgrading**
- Does stored data from the previous version still load? Is there a way back if the new version fails?

**Everyone can use it**
- Do controls have a name for the screen reader, a size that can be hit, and text that grows with the system setting?
