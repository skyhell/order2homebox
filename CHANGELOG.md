# Changelog

All notable changes to this project are documented here. Versions follow the
repository's convention: a user-visible feature gets a minor bump, a pure
bug-fix or maintenance release a patch bump.

Each version links to its GitHub release, which carries the full notes.

## [0.16.0] — 2026-12-24

### Added

- **The unit price can be calculated right in its field.** Start it with `=`
  and a small calculator opens below: the four basic operations, parentheses
  and percent, where `=100+19%` is 119 as on a pocket calculator. Enter, a
  second `=` or leaving the field puts the result in, Escape brings the old
  price back. Going back into the field shows the calculation again, as long
  as the price is still its result. A calculator button in the field does the
  same for phones, whose decimal keypad has no `=` key. An unfinished formula
  blocks creating the item instead of booking it without a price.
- **Tooltips where the label alone does not say what happens**: price and
  quantity, the asset-ID and three-up checkboxes, applying a location to all
  cards, and the buttons that create, remove, clear or shut something down.

## [0.15.1] — 2026-09-12

### Fixed

- **Enter on the manual page cleared the whole series instead of creating the
  item.** "Felder leeren" was the first submit button in the form, and that is
  the button a browser presses on Enter in a single-line field — with
  validation switched off, so nothing stood in its way. It is not a submit
  button any more: Enter creates the item, and clearing now waits for the
  auto-save still on its way instead of racing it back into the file.
- **On a phone every page but the start page had become unreachable.** The
  navigation links are hidden below 640 px, and 0.15.0 removed the link under
  the fetch form that used to lead to manual entry — so there was no way in at
  all. The links keep a row of their own there now and scroll sideways in it.
- **The next item of a series could be filed in the wrong place.** A location
  typed into "+ new location" is resolved while the item is created, and the
  card's dropdown still says nothing — so the card rebuilt after a reload
  started from that empty dropdown. Where the item actually went is remembered
  with it now.
- **A long series made its own page slower with every item.** Each finished
  item asks the server for its label image again on every visit, without end.
  The ten most recent are shown, and the page says how many it is not showing.

## [0.15.0] — 2026-09-12

### Added

- **Entering items by hand was a link under the fetch form, and everything
  typed there was gone as soon as one item was created.** It is a page of its
  own now, "Manuell", right after "Neue Bestellung" in the navigation bar. It
  is the familiar edit page without the shop dropdown — nothing was fetched
  here, so the shop is simply typed — and it keeps what was entered: after an
  item is created, the next card is there again with the same values, so a
  series of similar items only needs the one thing that differs to be changed.
  The values survive leaving the page and a restart, and "Felder leeren"
  starts a fresh series. The manual page has a draft of its own
  (`data/manual.json`), so a fetched order and a hand-entered series no longer
  displace each other.

## [0.14.1] — 2026-09-11

### Fixed

- **The new shop field left the order row unreadable.** The meta card was a
  single flex row shared by all three fields, and of the third each one got,
  120 px go to its label alone — so the shop dropdown, two controls wide as
  soon as "Sonstiges" is picked, was squeezed down to its arrow with the
  selected shop no longer legible at all. The card is a two-column grid now:
  the shop keeps the first row to itself, order number and date share the
  second.
- **Every page scrolled sideways on a phone.** The navigation bar drops its
  links below 640 px but kept the app name next to the language switch, theme
  toggle and logout link — together wider than a 400 px screen, and none of
  them can shrink. The name goes on a phone now; the icon beside it is still
  the way back to the start page.
- **The line above the form kept naming the shop the page was opened with.**
  It is rendered once on the server, which was right while the shop was a
  hidden field — but 0.14.0 made it editable on that very page. It follows the
  dropdown (and a typed custom name) as it changes now; the sentence itself
  still comes from the locale file, only the shop name is filled in.

## [0.14.0] — 2026-09-11

### Added

- **The shop on the edit page was a hidden field, so manual entries always
  landed in Homebox as "Amazon" and could not be corrected afterwards.** The
  shop is now a visible, editable dropdown on the edit page itself (not just
  on the start page before a fetch), and it carries the choice made there into
  "enter manually" instead of dropping it. A new "Sonstiges …" option also
  accepts a shop name of its own for orders from anywhere the app has no
  scraper for — it round-trips through a saved draft and reaches Homebox's
  purchase reference exactly as typed.

## [0.13.6] — 2026-09-11

### Fixed

- **A new Lagerort typed into "+ Neuer Lagerort" was silently dropped when
  "Artikel anlegen" was clicked without first pressing that box's own "Anlegen"
  button.** That button lives inside the same form as everything else, so htmx
  submitted every card's new-location field along with it — and since they all
  shared the same field name, the request always read whichever card happened
  to come first, not the one actually clicked. A failed attempt then replaced
  the location `<select>` with a bare error message, dropping the field
  entirely. Typing a name and creating the item now resolves it to an existing
  or newly created location either way, and a failed manual "Anlegen" no longer
  costs the card its `<select>`.

## [0.13.5] — 2026-09-01

### Fixed

- **After "Alle anlegen", the reprint buttons on the result page wrote into the
  wrong draft entry — or none.** The page numbered its cards by their position
  in the list, while the draft is keyed by the card's index in the edit form.
  Any card `/create` skips leaves a hole between the two — a card already
  created by its own button, or one removed in the UI — and every card after it
  then sent a stale index with its reprint. The asset ID guarding
  `draft.update_print_result` kept that from landing on another item, so the
  result was silently dropped instead: a reprint that worked was gone again
  after a reload of `/edit`, which showed the status from creation time. The
  form index now travels with the card.
- **`O2H_LABEL_QR_PER_ROW=4` printed two codes from a fresh card and three from
  a request.** The card was the last place left reading the setting untrimmed:
  4 is not 3, so the three-up box came up unticked and the card fell back to two
  codes, while `/label?count=4` and `/print` clamp to the three the renderer can
  actually draw. The card clamps first now, like everything else that answers
  for a count.

### Changed

- **The README promised more of the test print than it shows.** It called the
  test label "what the printer will actually emit"; that holds for the codes per
  row, but the test print always carries the asset ID, which item labels only do
  when their box is ticked.

## [0.13.4] — 2026-08-29

### Fixed

- **Ticking "drei nebeneinander" erased the asset-ID choice instead of hiding
  it.** The ID box is disabled at three codes per row — and a disabled checkbox
  is not submitted at all, so the answer never reached the server: it survived
  only in the page itself. After a reload of `/edit`, unticking the box left the
  ID off, and the next label came out without it. What was asked for is now kept
  beside what was printed, in the draft as well as on the card, so the box comes
  back with the count.

## [0.13.3] — 2026-08-29

### Fixed

- **A reprint with no printer left the earlier "Etikett wurde gedruckt"
  standing.** That case returned before writing anything into the draft, unlike
  both other outcomes of a reprint, so a reload of `/edit` brought back the
  success of a label printed earlier — next to the boxes the failed attempt had
  meanwhile changed. The attempt is recorded now, the way the item cards have
  always recorded it.
- **The test print on the settings page ignored the rule the rest of the app
  follows.** It asked for the configured count *with* the asset ID, so where
  `O2H_LABEL_QR_PER_ROW=3` it printed the one layout no other route can produce
  any more: three codes with the ID squeezed under each. A test label that shows
  what the printer will emit has to be the label an unticked three-up box makes,
  and now is.
- **A count above three put the asset ID back on the label.** The renderer draws
  three codes at most, but the routes that decide whether the ID still has room
  compared the untrimmed number — so `/label/…png?count=4`, or
  `O2H_LABEL_QR_PER_ROW=4`, meant three codes *with* the ID after all. Trimming
  the count to what can be drawn is one function now, and every caller that
  reads a count asks it before it answers for the ID.

## [0.13.2] — 2026-08-25

### Fixed

- **A reprint from the result card forgot the layout it had just printed.**
  Only the print *result* was written back into the draft, so after a reload of
  `/edit` the card showed the checkboxes and the preview of the label from the
  moment the item was created — with "Etikett wurde gedruckt" standing next to
  a label that had never come out. The count and the asset ID are now stored
  with the result.
- **The preview could show an asset ID that three codes leave no room for.**
  `/print` drops the ID at three per row, the preview route did not, and an
  unticked box asking for "the configured count" meant three codes again where
  `O2H_LABEL_QR_PER_ROW=3` — a checkbox that could not be turned off. Both
  routes now resolve a request the same way: one definition of what an unticked
  box means (the configured count, or two where that is three), and the same
  rule about the ID everywhere.

## [0.13.1] — 2026-08-24

### Fixed

- **Two or three codes per label can be chosen on the result page too.** The
  card shown after an item was created only *replayed* the count it had been
  printed with — it was baked into the reprint button — so the decision one
  actually makes with the first label in hand ("this part is tiny, three would
  do") meant going to *Print label* and typing the asset ID in again. The card
  now carries the same *Three small labels instead of two* checkbox as the edit
  card and the reprint page, with the preview following it; the asset ID greys
  out while three are selected, because there is no room for it beside them.

## [0.13.0] — 2026-08-16

### Changed

- **The shop sessions have their own menu entry** (between *Text label* and
  *Settings*) instead of sitting at the bottom of the settings page. They are
  the one thing there that is not set up once and forgotten: a session expires
  every few weeks and has to be pasted in again, usually right after a fetch
  failed. The banner about an expired session now links straight to that page,
  and the settings page is down to the connections and the printers.

### Added

- **Several print agents, and each computer prints on the one in its own room.**
  The app knew exactly one Raspberry Pi, named in `.env` — so a second QL-500
  meant a second installation. Printers are now a list managed on the settings
  page (name, address, API key), and *which* of them a browser prints on is kept
  in a cookie on that computer: the machine in the workshop keeps printing in
  the workshop while the one in the office prints in the office, with one
  server. Each printer has its own status row, test print and shutdown button;
  the pages that print name their target once there is more than one to choose
  from. Existing installations need to change nothing — as long as no printer
  was added, the `.env` values *are* the list, and the first added one takes
  them along into `data/agents.json`. The keys are stored encrypted with the
  same key file as the `.env` secrets and are never rendered back into the page.
  The print agent on the Pi is unchanged: further Pis just run the same
  installer, no update of the existing one.

## [0.12.1] — 2026-08-16

### Fixed

- **The history on *Print label* stayed empty.** The field there had the same
  drop-down as the order number since 0.12.0, but it was filled in one single
  place: when an ID was typed into that page itself. Every asset ID that came
  the normal way — an item created on the edit page, a label sent to the
  printer — passed it by, so the list never appeared for anyone who prints the
  way the app is meant to be used. An ID is now remembered wherever the app
  handles one: when the item is created (even if its label is not printed right
  away — that is precisely the case a reprint is for) and on every print
  attempt, refused ones included. The item name is kept alongside and shown next
  to the ID, because eight bare numbers say nothing about which label is which;
  reprinting keeps the name a created item brought along. Entries stored by the
  previous version are read unchanged.
- **A failed print stayed on the item card after the reprint had worked.** The
  card had two places for the same answer: the automatic print when the item was
  created wrote above the controls, the *Print label* button swapped its result
  into a span behind the button. Plugging the printer in and printing again
  therefore put a green *Printed ✓* next to a red *Print failed* about the same
  label. Both now write into one box below the controls, so every attempt
  replaces the answer of the one before — and a reprint that worked is also
  stored, instead of the old failure coming back with the next visit to the edit
  page.
- **Print errors said what the operating system said.** A printer that was off
  or unplugged came out as `[Errno 2] No such file or directory: '/dev/usb/lp0'`
  in the middle of a line of JSON. The two everyday causes — printer not
  connected, print agent not reachable — are now named in a sentence, in German
  and English, with the agent's own wording kept small behind it. Anything not
  recognised is still shown word for word; guessing wrong would be worse than
  not guessing.
- **The green *Printed ✓* on *Text label* stood above the next label.** The
  message was tied to the box it was swapped into, not to the label it came
  from, so it stayed there until the page was reloaded — on a tool built to
  print one label after another, that means it described the wrong text most of
  the time. Typing a new line, picking one from the history or changing the
  height now clears it, and an answer that arrives after such a change no
  longer puts the badge back. Failed prints keep their message: those are about
  the job, not about the text.

## [0.12.0] — 2026-08-11

### Added

- **The order being edited survives a page change.** *Review and edit items*
  only ever existed as the answer to `POST /fetch` — it had no address of its
  own and nothing was stored, so one click on *New order*, *Print label* or
  *Settings* threw the fetched order away, including everything already typed
  and the cards of items already created in Homebox. The state of the page now
  lives in `data/draft.json`: it is saved while typing and once more on the way
  out, and a nav entry with the number of cards leads back from anywhere. Items
  already created come back as result cards with their asset ID and reprint
  button, never as an input card that would create them a second time. Removed
  cards stay removed without shifting the indexes of the others. Replaced only
  by the next fetch (or *enter manually*) — it never expires on its own.

- **A history on the input fields that get the same values over and over.** The
  order number, the Homebox link/asset ID on the reprint page and both text
  label lines now carry a small arrow; it opens the last eight entries with the
  most recent one on top, and a click fills the field. An order number brings
  its shop along, so picking one also selects the right shop — the same number
  at another shop is a different order.

  Remembered on submit, not on success: expired cookies, a changed shop page or
  a printer that is off are exactly when the same value is wanted again right
  away, and a history that fills only after things worked would be empty then.
  The one exception is an input the app itself rejected as no asset ID — a typo
  is not worth offering again. The entries live in `data/prefs.json` next to the
  last used location; the chips on the text page sit next to the per-line lists,
  so a whole label is still one click.

- **The rest of those three pages starts where it was left, too.** The shop on
  *New order* is the one the last order number came from instead of always
  Amazon, and the copy count on *Print label* and *Text label* starts at the
  number last printed instead of always 1 — kept apart per kind of label, since
  QR labels and text labels are different habits.

### Fixed

- **The browser tab has an icon.** The app never declared one, so every tab
  showed the browser's blank page symbol and a pinned tab was unidentifiable.
  The cube from the navbar now ships as `favicon.svg` (used by anything modern),
  as a 16/32/48 px `favicon.ico` for everything else, and as an
  `apple-touch-icon.png` for the iOS home screen. It sits on a filled blue tile
  because the bare outline is unreadable at 16 px; `/favicon.ico` answers the
  request every browser makes on its own, without a login.

### Changed

- **"Print asset ID below the QR code" starts unticked.** The QR code carries
  the asset ID anyway, so printing it as text below mainly costs tape. The
  checkbox is still on every item card and every print button, and
  `O2H_LABEL_SHOW_ASSET_ID=true` in `.env` brings the old preset back.

- **The item name on the edit page is a text box that grows with its content.**
  It was a single-line input, and marketplace names run to 200 characters — the
  text ran out of the field sideways, so reading the end or correcting something
  in the middle meant scrolling inside the line and never seeing the whole name.
  Name and description now both wrap and grow while typing, up to about six
  lines; beyond that the box itself scrolls. Line breaks are collapsed to spaces
  when the item is created, because a Homebox item title is a single line.

## [0.11.0] — 2026-08-07

### Added

- **Three QR codes across the width.** A checkbox on every item card and on the
  *Print label* page, for small parts you have several of: three identical codes
  instead of two, cut into three labels. On an item card the choice travels into
  the result card, so a reprint produces the same label.

  The asset ID is not printed with it. A three-up cell is 102 px and an id like
  `12345-678` is 121 px at the default size — it would print straight across the
  neighbouring code and make it unscannable. The checkbox for the id is unticked
  and disabled while three-up is on, `/print` refuses the combination, and the
  renderer now shrinks the id to fit its cell as a last resort, because
  `O2H_LABEL_QR_PER_ROW=3` and `O2H_LABEL_SHOW_ASSET_ID=1` can still be set
  together in `.env` — that produced an overlapping label before.

  What it costs is stated on the card rather than left to be discovered: with a
  39-character QR URL the module scale drops to 2 px (0.17 mm) and the code to
  4.9 mm, which is at the edge of what a phone camera reads. The integer module
  scale makes this a cliff, not a slope — 90 px of box over 33 modules gives 2,
  and 2.7 is not available. Confirmed scanning off real DK-22211 tape with an
  iPhone 13 Pro, which is well below the usual rule of thumb.

- **Correcting the quantity on an item card re-splits the price.** A card that
  arrives as 1 × 87.03 and turns out to be three pieces becomes 3 × 29.01, not
  3 × 87.03 — what the order actually charged is kept, and only its split
  changes. Same in reverse, so a typo corrects itself instead of leaving a
  wrong price behind.

  The sum is taken from the card as it was scraped, which is why a card that
  already comes with a quantity keeps its own total: 2 × 6.49 becomes 4 × 3.25,
  not 4 × 1.62. Editing the price re-bases the sum, so a manual correction is
  not undone by the next quantity change. Clearing the quantity field leaves the
  price alone rather than dividing by nothing.

  The sum being preserved is shown under the price, because a money field that
  changes on its own should say why. Commas keep commas.

## [0.10.0] — 2026-08-07

### Added

- **Control what a second text line costs in tape.** Two nested checkboxes on
  the text-label page, three modes in all.

  *Keep the label height with two lines*: the second line fits into the room the
  first one alone would have taken, in smaller type, instead of making the label
  longer. The switch exists because the two goals cannot both be met — the type
  size follows from the *width*, so pinning the height means the text no longer
  spans it. Where that would go too far the label is allowed to grow after all:
  below roughly 3 mm of type a label stops being readable.

  *Length over legibility* (only offered once the first box is ticked) drops that
  floor. The label then keeps the length of a single-line one whatever the type
  size ends up being. `Werkstatt` / `Regal 3` goes 156 px → 95 px → 70 px across
  the three modes, the last at 1.6 mm of type: readable up close, not from
  across the room.

  Three properties it is safe to rely on: neither mode produces a label *longer*
  than leaving both boxes off, the second is never longer than the first, and
  neither does anything at all to a single-line label. The choice is remembered
  in `data/prefs.json`, following the label that was actually printed — the same
  rule the history and the last-used location use.

## [0.9.1] — 2026-08-07

### Added

- **One command converts an existing `.env` to encrypted secrets.** Fresh
  installs have stored `O2H_HOMEBOX_PASSWORD` and `O2H_PRINT_AGENT_API_KEY` as
  `enc:` values since 0.1.0, but `update.sh` deliberately never touches `.env` —
  so anything installed before that automation kept its plain-text password
  forever, and nothing in the project could change that.
  `install/encrypt-env.sh` (or `python -m app.encrypt_env`) now does it in one
  go, then restarts the service and checks `/health`.

  It reads the values with python-dotenv, the same parser the app itself uses,
  instead of guessing at the quoting: encrypting a value the app would have read
  differently stores a password nobody typed, and the Homebox login then fails
  with a perfectly valid-looking `enc:` value in `.env`. Every new token is
  decrypted back and compared before anything is written; if one does not match,
  the file is left untouched. A line the parser cannot read is skipped rather
  than rewritten. Comments, order and unrelated keys stay byte-identical, the
  old file is kept as `.env.bak`, and a second run does nothing.

  Both the rewritten file and the backup are created with the original
  permissions from the first byte rather than widened and chmod-ed afterwards.
  The output says plainly that `.env.bak` still holds the secrets in plain text
  and has to be deleted once the new file is known to work — leaving it next to
  the encrypted `.env` would hand the password to the next snapshot anyway. It
  also points out that a successful `/health` only proves the service started:
  the Homebox client connects lazily, so the settings page is what proves the
  decrypted password actually logs in.

- **A command for changing the Homebox password.** Once the password is stored
  encrypted the line in `.env` can no longer just be edited, so
  `install/set-homebox-password.sh` (`python -m app.set_secret`) does it: it
  asks twice without echoing, **logs into Homebox with the new password before
  `.env` is touched**, then encrypts it with the existing key file, replaces the
  line and restarts the service. A typo is refused at the prompt rather than
  taking the app down at the next restart, and the password never reaches the
  shell history or the process list.

  It does not go through the app's own Homebox client on purpose: importing that
  builds the settings, which decrypt whatever is in `.env` right now — and a
  lost key file or a mangled `enc:` value is exactly when this command is the
  fix. It has to run when the app itself cannot. `--no-verify` sets the password
  while Homebox is unreachable. No `.bak` is written here: it would preserve the
  very secret being retired. Every line assigning the key is replaced, not just
  the last one python-dotenv would use, so no earlier line keeps the old value.

### Fixed

- **The installer no longer passes secrets as command-line arguments.**
  `install-in-lxc.sh` called `python -m app.encrypt "$PASSWORD"`, which put the
  Homebox password in the container's process list for the duration of the call.
  It is piped in now (`app.encrypt --stdin`).
- **A corrupted `enc:` value reports what to do about it.** A token that picked
  up a non-ASCII character — a smart quote from a copy-paste, say — escaped as a
  bare `UnicodeEncodeError` and stopped the service with a traceback instead of
  the message naming the key file and the fix.

## [0.9.0] — 2026-08-07

### Added

- **Text labels.** A *Text label* page prints one or two lines and no QR code,
  for everything that is not a Homebox item. The type size is not a setting:
  each line is grown until it spans the tape width, so a short line prints
  larger than a long one beside it. A cap of 110 px (≈ 10 mm) per line keeps a
  two-letter label from printing 3 cm letters across a hand's length of endless
  tape, and the line height is measured from the ink rather than the font
  metrics, so unused ascender space is not printed as blank tape.

  The preview is the real rendering fetched from the server, not a CSS
  imitation — what it shows is the PNG the printer gets. The last eight texts
  printed come back as one-click chips; they live in `data/prefs.json` and so
  survive restarts and updates. A text is only remembered once a label really
  came out, the same rule the last-used location follows.

## [0.8.1] — 2026-08-07

### Fixed

- **A mistyped asset ID is refused instead of printed.** The label tool
  accepted one to five digits on each side of the dash, but Homebox only ever
  hands out `{3+}-{3}` (`1` → `000-001`, `12345678` → `12345-678`), so `000-62`
  passed validation and produced a QR code pointing at an item that does not
  exist — a wasted label nobody notices until they scan it. The deep-link
  pattern was the same shape and therefore trimmed `/a/000-6290` down to
  `000-629` and printed *that*; it now hands the whole segment to the one
  validator.

- **The Homebox row on the settings page follows the connection again.** It
  stopped asking as soon as it was green, so it kept showing a state that could
  be hours old. The reason it had to stay quiet was `status()`: it called
  `_login()` directly, paying for a full login on every check. It now runs
  through the normal request path and checks with `GET /api/v1/users/self`,
  which reuses the cached token — a check costs one small request, a login only
  once the token expires. Both rows now poll in every state (Homebox every 30 s,
  the print agent every 10 s). A Homebox that does not serve that endpoint falls
  back to the old login check instead of reporting the connection as broken.

## [0.8.0] — 2026-07-29

### Added

- **"Apply to all cards" button** next to *+ New location* on every item card.
  One click copies a card's location to all the others, including a location
  just created inline — the other cards learn the new option first, otherwise
  they would silently keep their old one. The button only appears once a second
  card exists.

### Fixed

- **Updates reach the browser.** Static files are served without a
  `Cache-Control` header, so a browser could keep an old `app.js` for hours
  after an update and quietly run the previous version of a fix. `app.css`,
  `app.js` and `htmx.min.js` are now stamped with the file's mtime, which a
  `git pull` rewrites for every file it changes. The app version cannot serve
  as the stamp — fixes ship between releases, so two different files would
  share one URL.

## [0.7.0] — 2026-07-29

### Added

- **Per-item asset-ID checkbox on the edit page.** The label printed straight
  after creating an item always followed `O2H_LABEL_SHOW_ASSET_ID`; the only
  way to get a bare QR code was to change that setting for everything. The
  setting is now just the checkbox's default.
- The choice travels with the created item, so the **result card shows what was
  actually printed** — its checkbox and preview follow the item's setting
  instead of the global default.

## [0.6.0] — 2026-07-27

### Added

- **The location last used is pre-selected for every item of the next order.**
  It applies to all cards, not just the first, and to manual entry as well.

  The choice lives in `data/prefs.json` (new `app/prefs.py`), so it survives
  restarts and updates — `update.sh` never touches `data/`. It is written only
  once an item was really created in Homebox: a failed creation must not leave
  you with a location nothing ever landed in. A missing, corrupt or unwritable
  preference file is swallowed, because losing a pre-selection may never break
  creating items.

## [0.5.0] — 2026-07-27

### Added

- **Shut down Pi** button on the settings page, behind a confirmation prompt.
  The agent gains `POST /shutdown` protected by the existing API key.
  Privileges stay narrow: a sudoers drop-in lets the service user run exactly
  `/usr/sbin/shutdown -h now` as root — no shell, no reboot, no caller-supplied
  arguments. Both deploy scripts install it, validate it with `visudo` and
  remove it again if it is rejected, because a broken drop-in would lock `sudo`
  for everyone.
- **Connection rows update themselves.** The print-agent row polls every 10 s.
  The Homebox row only retries while it is broken — each of its checks is a
  full login, unlike the agent's cheap `/health`.

### Fixed

- **The settings page hung on an unreachable host.** Rendering awaited both
  connection checks, and a switched-off machine answers with nothing at all, so
  the request sat out the full timeout before any HTML was sent — measured at
  5.4 s, against 0.02 s now with the same dead agent.
- **The status could be served from the browser cache.** The polled fragment is
  now `no-store`.
- **"Pi is shutting down" never went away.** It now clears as soon as the agent
  stops answering — while the Pi is still going down it keeps replying, so the
  note survives exactly as long as it is true.
- **Test print and shutdown are hidden while the agent is unreachable** — both
  could only fail there.
- **The update scripts could not update themselves.** They pulled and then kept
  running the old copy, so a step added upstream was silently skipped until
  someone happened to run the update twice — which is how the shutdown sudoers
  rule went missing on the first try. They now hand over to their new version
  once, carrying the starting revision so the second run still installs
  dependencies and restarts the service.

## [0.4.2] — 2026-07-27

### Fixed

- **The per-item *Print label* button printed the wrong label.** A result
  card's print controls sit inside `#create-form`, and htmx adds the enclosing
  form's fields to every POST — where they even override `hx-include`. With
  identical input names in every card, `/print` received `asset_id` and
  `show_text` once per card and Starlette's `FormData` kept the last one, so
  any card's button printed the **last** card's asset id with the last card's
  checkbox state. The controls are now nameless and pass their values via
  `hx-vals`, which does win over the form values.

### Changed

- The label preview follows its *print asset ID* checkbox, so the picture
  always shows what the printer would produce.
- `install-pi.md` documents two pitfalls found while setting up a real Pi: the
  installer's first run can time out on its own health check while the venv is
  still building wheels (run it again — the API key is kept), and `.local`/mDNS
  does not resolve from a minimal Debian LXC.

## [0.4.1] — 2026-07-23

### Changed

- Maintenance only, no behaviour change: silenced two test deprecation warnings
  (Pillow `getdata()` → `tobytes()`, and `httpx2` as a dev dependency because
  Starlette's `TestClient` prefers it). Suite runs clean.
- Docs: UI screenshots added, Banggood scraper documented.

## [0.4.0] — 2026-07-22

### Added

- **Banggood** as a fourth shop, alongside Amazon, AliExpress and Temu. New
  self-contained scraper for the account order-detail page, verified against a
  real order. The purchase price is the grand total actually paid — after
  discounts and including shipping — split proportionally across items. A wrong
  order id or half-expired session redirects to the order list and raises
  `OrderNotFound`. Banggood appears automatically in the shop dropdown, cookie
  settings and error messages, because the UI is data-driven off the shop list.

## [0.3.0] — 2026-07-10

### Added

- **Animated dark/light toggle** — a circular wipe expanding from the toggle
  button (View Transitions API) plus an icon pop, falling back to a colour
  cross-fade, respecting `prefers-reduced-motion`.
- **Footer with version and docs link** on every page, read from the package
  metadata.

## [0.2.0] — 2026-07-10

### Added

- **Print a label from a Homebox link.** A *Print label* page takes an
  `…/a/{asset_id}` deep link, an `…/item/{uuid}` page URL (resolved via the
  API) or a bare asset ID, and reprints its label without going through an
  order. The printed QR always encodes the short, stable `…/a/{asset_id}` link,
  even when an item URL was pasted.

## [0.1.0] — 2026-07-10

First release. Create Homebox inventory items from Amazon, AliExpress and Temu
orders and print QR labels on a Brother QL-500 (DK-22211, 29 mm endless)
attached to a Raspberry Pi. All three scrapers verified end to end against real
orders.

- **Order scraping** from the order page using session cookies imported on the
  settings page, one scraper file per shop. Amazon with foreign-VAT price
  correction, AliExpress with per-character price spans and German day-first
  dates, Temu from the embedded `rawData` JSON.
- **Review & edit** before anything is created, with a per-item "create &
  print" button as well as a bulk create.
- **Homebox integration** — items with purchase details and the order number,
  supporting both the legacy and the new entities API (auto-detected).
  Locations are read live and new ones can be created inline.
- **QR labels** — exactly 306 px wide (29 mm @ 300 dpi), two QR codes side by
  side with the asset ID underneath, printed by a print agent on the Pi
  (`brother_ql`). Dry-run mode writes PNGs for development.
- **Web UI** — single-user login, Apple-style design with a dark-mode toggle
  and a DE/EN switch (German default).
- **Encrypted secrets (opt-in)** — `enc:…` values in `.env` with the key kept
  in `data/secret.key`.
- **Deployment** — Proxmox host script that creates the LXC, in-container
  installer and `update.sh`, plus `install-pi.sh` / `update-pi.sh` for the Pi.

[0.16.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.16.0
[0.15.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.15.1
[0.15.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.15.0
[0.14.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.14.1
[0.14.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.14.0
[0.13.5]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.5
[0.13.4]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.4
[0.13.3]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.3
[0.13.2]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.2
[0.13.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.1
[0.13.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.13.0
[0.12.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.12.1
[0.12.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.12.0
[0.11.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.11.0
[0.10.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.10.0
[0.9.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.9.1
[0.9.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.9.0
[0.8.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.8.1
[0.8.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.8.0
[0.7.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.7.0
[0.6.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.6.0
[0.5.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.5.0
[0.4.2]: https://github.com/skyhell/order2homebox/releases/tag/v0.4.2
[0.4.1]: https://github.com/skyhell/order2homebox/releases/tag/v0.4.1
[0.4.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.4.0
[0.3.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.3.0
[0.2.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.2.0
[0.1.0]: https://github.com/skyhell/order2homebox/releases/tag/v0.1.0
