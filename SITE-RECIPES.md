# Site recipes: what real sites need from an agent

Hard-won notes from driving real, logged-in sites through the broker. Every entry here
cost a failed run first. Add to this file the moment you learn something; that is the
rule, so the next agent doesn't pay for the same lesson.

## Driving any tab

- **Click like a person: `bb-click <owner> "<text or selector>"`** (or `tab.click_trusted()`
  in `broker_client`). It screenshots, finds the element's box, and sends a trusted
  `Input.dispatchMouseEvent` press and release at its center, then screenshots again and
  prints what changed (URL, title, DOM, new tab, HTTP errors). Trusted mouse clicks DO land
  in hidden tabs (tested 2026-10-31: `event.isTrusted` true in a hidden lease); only the
  reply to `mouseMoved` lags about 5 s there unless the tab is woken first; `bb-click` runs
  `Emulation.setFocusEmulationEnabled` + `Page.setWebLifecycleState active` before every click
  (the GitHub OAuth fix below), which also makes `visibilityState` read visible.
  Many sites ignore `element.click()` (`isTrusted` false) or need a user gesture to open a
  popup. `tab.click()` tries the script click first and retries trusted when nothing moves
  in 3 s, logging a line to `broker/click.log`.
- **Typing in hidden tabs:** `Input.insertText` often goes nowhere there. Set `.value` and
  fire `input`/`change` events for fields. On a tab the person is looking at, real input
  (`Input.insertText`) is the better choice, because many forms ignore values set from script.
- **Stuck in a hidden tab (blank page, 401/403, Sign in link) while his own tab is signed
  in:** `bb-click --check <owner>` says so plainly. Redo that one step visibly with
  `bb-click --visible <owner> "<button>"`, allowed only with `--matt-ok` (he said take over)
  or after he has been idle 10+ minutes; otherwise ask him in one line. Close the visible
  tab with `bb-close <owner>-visible`.
- **Look first, then fill, then read it back.** After filling, wait a couple of seconds
  and read every field again. Some forms re-render and silently wipe what you typed.
  Hand a page to the human only after the values have stuck.
- **Show a page once, then fill it.** Showing a page that is already open must never
  reload it. Fill after showing, never before, or the show wipes the work.
- **File uploads are the agent's own input.** `DOM.setFileInputFiles` fires trusted
  `change`/`input` events. The broker counts them as agent input, not human activity
  (fixed 2026-10-23).
- **Compare text ignoring whitespace.** Rich editors (Quill and similar) drop paragraph
  breaks from `innerText`, so a strict comparison fails on correct text.
- **A tab waiting on the human is his until he says done.** Authorize, login, captcha
  and "copy this code" pages stay open until he says he's finished and the result is
  verified. "Close tabs when done" means when *his* part is done, not the agent's step.
  On a timeout, extend the wait; never close and reopen the page (2026-10-24: an
  authorize tab was closed three times while he was on it).
- **Close and navigate only through the broker (`bb-close`).** Raw CDP calls
  (`/json/close/<id>`, `Target.closeTarget`, `Page.navigate` on the real browser port)
  skip the broker's human-is-working check and will close a tab out from under him.
  If a page looks stale, ask before closing it.
- **Never poll the broker's `/json` endpoints in a loop.** On the broker's proxy port,
  each `/json/list` call can create a hidden pool tab; a once-a-second watcher flooded
  the browser with about 30 blank tabs (2026-10-24). Use `bb-peek` or the broker's
  `/status` instead.

## Reading a site: first choice, then fallback

Sites change and tools break; that is normal, not an emergency. So every read gets an
ordered list of methods, tried in turn until one works. When a method breaks, move it
down the list or swap it out; the caller's command never changes. (Pattern borrowed from
[Agent-Reach](https://github.com/Panniantong/Agent-Reach).)

The default order, cheapest and sturdiest first:

1. **The site's own API or a local CLI** (`gh` for GitHub, WP-CLI/REST for WordPress,
   `yt-dlp` for video info and subtitles). No tab, no rendering.
2. **`fetch()` inside a logged-in tab.** Run it in the page's JavaScript context so it
   carries the session cookies, against the same JSON endpoints the site's own UI calls.
   Structured data, no DOM parsing.
3. **Read the rendered DOM** in a hidden broker lease. Slowest and most fragile; it
   breaks when the markup changes.
4. **Show the page to the human** only when everything above failed, and say which steps
   were tried.

Rules for the list:

- **Record the order per site** in that site's section of this file, with the date each
  method was last seen working. A method that failed twice in a row moves down.
- **Fall through on a real failure only:** an error, an empty result, a login wall. A
  slow answer is not a failure.
- **Report which method answered,** so a silent fallback can't hide a broken first choice.
- **Our own stack only.** No outside paid readers or proxies (Jina, Exa, scraping
  services) in the list; if a site needs one, write down why and how we would replace it.

## Posting

- **LinkedIn composer:** attach the image first, then type. As soon as the text holds a
  link, LinkedIn swaps the media toolbar for a link preview and the Add media button
  disappears. Type paragraphs with `Input.insertText` plus two Enter keys between them.
  Filling the editor with `\n\n` renders as huge gaps.

- **LinkedIn composer from a hidden lease (verified 2026-10-23, new TipTap/ProseMirror
  editor):** open it by URL, `https://www.linkedin.com/feed/?shareActive=true`. Mouse
  clicks and Enter key events did nothing there. Buttons: `Runtime.evaluate` with
  `userGesture: true` and `button.click()` ("Media", "Upload from computer", "Next", "Post").
  Text: `editor.focus()`, select its contents with a DOM Range, `Input.insertText` per
  line, and for each line break dispatch a synthetic
  `KeyboardEvent('keydown', {key:'Enter', bubbles:true})` on the editor (blank line = two).
  Read back exactly with `[...editor.children].map(p => p.textContent).join("\n")`.
  Image: `Page.setInterceptFileChooserDialog` never fired; patch
  `HTMLInputElement.prototype.click`/`showPicker` to stash the file input in `window.__fi`,
  click "Upload from computer", then `DOM.setFileInputFiles` on that objectId, then "Next".
  In this editor, text first then image worked fine (the links did not hide Media).
  After Post, the toast's "View post" link holds `/feed/update/urn:li:share:<id>/`.
  Re-verified 2026-10-29: clicking "Media" now opens the file picker directly (no
  "Upload from computer" step), so the same `click` patch catches the input on the Media
  click; after `DOM.setFileInputFiles`, "Next" returns to the composer. Image first, then a
  text holding a link, kept the uploaded image (no link card).
- **LinkedIn tab left open after the post (2026-10-29):** `/release` answered "left_open:
  the human is working in it" and the leased tab was relabeled the human's own, though
  nobody touched it (the Post submit fires trusted events). Always check Brave's real tab
  list afterwards and close that tab by target id with `bb-close --matt-asked`.
- **LinkedIn native video from a hidden lease (verified 2026-10-31, 49 MB mp4):** same
  `click` patch and "Media" click as images; the input's `accept` includes `video/*`. After
  `DOM.setFileInputFiles` an "Editor" dialog (Back / Next) shows the video within seconds;
  "Next" returns to the composer and Post is enabled at once. The upload finishes AFTER
  Post, so keep the tab open until the toast's `/feed/update/urn:li:...` link appears
  (about 40 s here); closing early kills the upload. Two traps: the page holds several
  hidden `[role=dialog]` caption-settings boxes ("Reset | Done"), so don't read buttons by
  dialog role; find the composer by climbing from the editor to the ancestor that holds
  the Post button, then count `video` in it. And the toast regex can also match other feed
  posts, so open the URL and read the text back before calling it yours. LinkedIn renders
  links in the text as `lnkd.in` short links; that is normal, not a typo.

- **X (Twitter) composer:** Draft.js ignores `Input.insertText` AND `document.execCommand`
  in a background tab, so the composer stays empty. Show the composer as a visible tab
  (`bb-show https://x.com/compose/post`, ideally on a machine nobody is using), then type
  with `Input.insertText`, attach with `DOM.setFileInputFiles` on
  `input[data-testid="fileInput"]`, and click `tweetButton`. Check the attachment `img`
  appears before you post.

- **X text posts and replies, no typing (2026-10-25):** skip the composer entirely. In a hidden
  lease, call `Emulation.setFocusEmulationEnabled` (enabled: true), then open
  `https://x.com/intent/post?in_reply_to=<status id>&text=<url-encoded text>` (drop
  `in_reply_to` for a new post). X fills the composer itself, so Draft.js never sees a
  keystroke. Read the textarea back, check `tweetButton` is enabled, click it, then confirm
  the post on `/<handle>/with_replies`. Media can go in the same hidden intent composer (see below).
  The profile timeline can lag several minutes after a post, so it is NOT proof of failure. Confirm with
  `x.com/search?q=from%3A<handle>%20%22<phrase>%22&f=live` instead. If you retry anyway, a CreateTweet
  reply with error 187 "Status is a duplicate" means the first try already posted (2026-10-25).

- **X post with native video, then a thread, all hidden (verified 2026-10-31):** no visible
  composer needed. Open the intent URL with the text, then `DOM.setFileInputFiles` on
  `input[data-testid="fileInput"]` in that same intent composer. `[data-testid=attachments]`
  reads "<file>: Uploading" and then "<file>: Ready"; `tweetButton` stays disabled until
  then (under a minute for 49 MB / 46 s). Before clicking, wrap `fetch` and
  `XMLHttpRequest` in the page to keep the `CreateTweet` response; its
  `data.create_tweet.tweet_results.result.rest_id` is the new status id, so each next post
  goes in as `intent/post?in_reply_to=<that id>&text=...` with no search step (5 posts in
  about 75 s). Verify with no tab at all:
  `https://cdn.syndication.twimg.com/tweet-result?id=<id>&token=4` returns the text (URLs
  as t.co plus `entities.urls[].expanded_url`) and a `video` field. A hidden status page
  sometimes leaves a trailing link out of `tweetText`, so a DOM readback of the last URL
  is not proof it is missing.
  On a 61 MB / 2:01 video (2026-11-21) the upload took ~2 min and the page once threw "Inspected target
  navigated or closed" mid-upload (nothing posted): retry Runtime.evaluate on that error instead of dying. The
  CreateTweet wrap also missed the main post's response once even though it posted; confirm with the from:
  search before any retry. Long posts (>280) on @NiceDreamzApps are allowed: tweetButton is enabled with text only.

- **Reddit comments:** skip the composer. In a logged-in tab (a background tab is fine),
  read `modhash` from `/api/me.json`, then POST `/api/comment` (`api_type=json`,
  `thing_id=t3_<id>`, `text`) with the `X-Modhash` header. Confirm it worked by reading
  `/user/<name>/comments.json`. Reddit's site-wide search ORs your words, so search per
  subreddit (`/r/<sub>/search.json?restrict_sr=1`) with exact phrases.

- **Reddit chat DM reply (verified 2026-11-03, hidden lease):** open the `/chat/room/<id>` URL, wait ~8 s,
  walk every shadow root. The composer is the `textarea` labeled "Write message" (skip `g-recaptcha-response`);
  set its value with the native HTMLTextAreaElement setter + an `input` event. The send button's aria-label is
  exactly "Send message". A loose `/send/i` match hits "Send media" first and sends nothing. Read the last
  timeline text afterward: your username plus the message means it went out, and the box goes empty.
- **AlternativeTo app submission (verified 2026-11-03, hidden lease):** sign in with "Google" (Brave is not
  logged into GitHub), pick the account, then "Keep <username>" and click the verify link from the Gmail it sends.
  The form at /manage-item/ is React: set inputs with the native value setter, and select fields by
  `input[name=..],textarea[name=..]` because a bare `[name=description]` hits the page's meta tag first.
  Tags, platforms and author are react-select (`#react-select-<field>-input`; type, wait, mousedown the option).
  Picking "Open source" requires `sourceUrl`. After submit comes /manage-add-alternatives/: suggestion cards are
  `div[role=button]` (JS `.click()` toggles them; a trusted click on the name opens the app page instead), then
  "Next: add from its alternatives", "Submit 1 alternative", and a $9 priority popup: click "No thanks, continue".
  Do the whole thing in one lease; closing the tab loses unsaved picks.
- **Reddit native video post with body text (verified 2026-10-31, 49 MB mp4, hidden lease):**
  PRAW's `submit_video` can't attach body text, so use the new Shreddit composer at
  `/r/<sub>/submit/?type=IMAGE`. It is one form (no tabs) with title, flair and body; the
  attachment lives in a hidden `r-post-media-input` inside
  `faceplate-form-section name="type" pattern="IMAGE|VIDEO"`. Steps: `DOM.setFileInputFiles`
  on `r-post-media-input`'s shadow `input[type=file]`; wait until its shadow text loses
  "Uploading..." and `.value` holds `url` + `posterUrl` (Reddit makes the poster itself).
  Title: shadow `textarea` of `post-composer-title`, set the value, then fire `input`. Body: click
  the "Switch to Markdown" button and set the value of the shadow textarea of
  `shreddit-markdown-composer`. Flair: the trigger button is in shadow DOM, so `bb-click` text
  search misses it; script-click it, click "View all flairs", then trusted-click the radio
  (scroll it into view first, because the dialog footer covers the lower rows), then "Add".
  **The trap:** the form drops the video unless the hidden `input[name=type]` reads `VIDEO`
  and that section's `<fieldset>` is enabled. Otherwise the post goes up as text only, with
  no error. Set both, then do a dry run: wrap `fetch`, catch the `/svc/shreddit/graphql` body
  holding `CreatePost`, reject it (nothing is sent; a red "Form submission failed" bar is the
  only effect), and check that `variables.input` has `video:{url,posterUrl}`, `content.markdown`
  and `flair`. Then let the next click through. The response's `createSubredditPost.post.permalink`
  is the post. The toolbar video button in Markdown mode does nothing, and in rich-text
  mode it adds the video inline instead of making a native video post. Confirm with the API
  (`/by_id/t3_<id>`): `is_video` true, `post_hint` `hosted:video`,
  `media.reddit_video.transcoding_status` `completed`, `selftext` complete.
  **Additions (2026-11-01, mini, r/LTXVideo dry runs):** (1) In a hidden tab the upload sits on
  "Uploading..." forever with zero network traffic until you send `Emulation.setFocusEmulationEnabled`
  (enabled) and `Page.setWebLifecycleState` (active); then it finishes in about 30 s. (2) There are two
  `faceplate-form-section name="type"` sections. The one to fix is `[pattern="IMAGE|VIDEO"]`, and its
  `fieldset` is the disabled one; the first section (`TEXT|VIDEO|...`) is the wrong one. (3) The "Switch to
  Markdown" button can be hidden in the responsive toolbar: trusted-click "More options", then the
  "Switch to Markdown" menu item. The body textarea lives in nested shadow roots, so search recursively,
  trusted-click it and use `Input.insertText`. (4) Switch to Markdown and type the body BEFORE attaching the
  video. (5) Wait for the Post button's `disabled` to clear after `ValidateCreatePostInput`, then trusted-click it.
  (6) Match the dry-run intercept on `"operation":"CreatePost"` exactly, because draft autosaves carry the word too.
  Working script: mini `~/scripts/reddit-ltx-post/post.py` (`--dry` / `--real`).

- **Reddit CHAT (`/chat`), reading and replying from a hidden lease (verified 2026-11-01).**
  Chat is invisible to the inbox API, so `/api/me.json` and `/message/unread` never show it.
  The shadow roots here ARE walkable, so a recursive `n.shadowRoot` walk works where a plain
  selector returns 0. Thread list: collect every `A` whose `getRootNode().host.tagName` is
  `RS-ROOMS-NAV-ROOM`; the link text is `<who> <time> <newest line>`, so a thread is unread
  when that text has no `You: ` after the timestamp. Open one room directly at
  `https://www.reddit.com/chat/room/!<id>%3Areddit.com`.
  **The composer is a plain `TEXTAREA`, but it is NOT the only editable box on the page.**
  The "Today" date divider also matches `contenteditable`/placeholder probes and sits above
  it. Taking the first match clicked the divider and typed nothing. Collect every editable
  box, sort by `getBoundingClientRect().y` descending and take the BOTTOM-MOST one. Click it
  with `Input.dispatchMouseEvent`, send Cmd+A then Backspace first (drafts persist per room),
  then `Input.insertText`, which does land here unlike most hidden tabs. Read the textarea
  back before pressing Enter, because a bare Enter sends and a miss would post a blank or a
  stale draft. Keep the message to ONE paragraph: every Enter sends, so a blank line between
  paragraphs posts two messages (use Shift+Enter if you really need a line break). Confirm by
  re-reading the room's own nav entry and looking for `You: <first words>`.
  **Never key a watcher's state on that row's full text.** The display name on the left is
  lazy-loaded, so an early read renders `batcarpet121 Oct 1 batcarpet121: Apologies...` as
  `Oct 1 : Apologies...`. Every row then looks changed and the watcher re-sends the whole
  list (13 false alarms, 2026-11-01). Key on the message BODY only: split after the
  timestamp (`\d{1,2}:\d{2} (AM|PM)` or `Mon D`), drop the speaker before the first colon,
  store what is left. Decide "this one is mine" on a literal `You` speaker, never on an
  empty one, so a name that hasn't loaded errs toward notifying instead of swallowing a
  real reply. Same shape applies to any lazy-rendered list you diff between runs.

## Privacy opt-out forms

- **Same-vendor families:** TruePeopleSearch, CyberBackgroundChecks,
  SmartBackgroundChecks, Advanced Background Checks, FamilyTreeNow and USPhonebook share
  one flow. Step 1 is name + email + captcha, and the site emails a link. Step 2 is a
  form at that link (DOB, phone, address) + captcha. Step 1 alone removes nothing;
  you're done when the "Privacy Request Processed" email arrives.
- **BeenVerified family** (also NeighborWho, PeopleSmart): picking "Delete" without an
  account flips the request back to "Do Not Sell" and clears the account answer. For
  people without an account, "Do Not Sell" plus "No, I do not" is the path that works.
  One request per email address.
- **Acxiom:** the US form lives in a cross-origin iframe built with ASP.NET UpdatePanels
  and a SlimSelect multi-picker. Select segments through the page's own widget API in
  the frame's main world (`optoutChoicesDropdown.setSelected([...])`). Every name,
  phone, email and address needs its own **Add** click before Submit, or the server
  rejects the form as empty. A confirmation email link follows, with a captcha.
- **Whitepages:** paste the profile URL, confirm the person, choose a reason, then a
  robot phone call reads you a code. A human has to answer the call.
- **Captchas are solved for the owner, on their own trusted systems.** Fill everything,
  verify it stuck, then run `bb-captcha <owner> checkbox` and work through it in one quiet
  session. Only when it cannot be solved (phone call, one-time code) hand over with one
  line naming the exact button on screen.

## Apple developer sites

- **Feedback Assistant / developer.apple.com:** when the session is cold, a hidden tab
  lands on `idmsa.apple.com/IDMSWebAuth/signin` with the form inside a cross-origin
  iframe, so `document.body.innerText` reads empty. Treat an empty body on idmsa as
  "signed out": stop and ask, never sign in. If the person signs in while the tab is
  open, the broker marks it as his and `/release` leaves it open; the session cookie
  then carries to new tabs, so re-run from a fresh lease only after he says go.
- **Feedback Assistant form (signed in, hidden tab works):** `/new` lists areas as
  buttons, and clicking one creates a draft right away. Delete any draft you open by
  mistake. API and entitlement reports go under "Developer Technologies & SDKs", which
  has platform, technology (e.g. App Intents Framework) and type selects. Setting the
  values natively and firing `input`/`change` sticks. Submit opens a "Missing Files"
  modal; "Submit Without Files" files it, and the URL becomes `/feedback/<FB number>`.
- **Native confirm dialogs freeze `Runtime.evaluate`** (the Feedback Assistant draft
  Delete, for example). Click from a `setTimeout`, then wait for
  `Page.javascriptDialogOpening` on a session that already ran `Page.enable`, and answer
  it with `Page.handleJavaScriptDialog`.
- **DTS code-level request** (`developer.apple.com/contact/request/code-level-support/`):
  it requires Steps to Reproduce, the Xcode and macOS versions, and a runtime platform
  plus version. Get those approved along with the description before you start.
- **DTS needs a test project:** answering "No, I don't have a project" hides the whole
  request section and the Submit button. The section shows for a moment if you fill
  fast, but it's gone a few seconds later and the hidden fields read `null`. A DTS
  request requires answering Yes (the project goes in a reply to the acknowledgement
  email). Without a project, the request belongs on the Developer Forums. Answering Yes
  and then "Problems with an Apple framework API" brings back the request fields. There's
  no upload field. The page only says "Your request has been sent", and the Case-ID
  arrives within about a minute in an email from dts-help@apple.com. Reply in that
  thread with the zipped project (max 50 MB, about 250 source lines).
- **Developer Forums first-time setup** (`developer.apple.com/forums`, then your profile):
  the first post asks for Forums Setup: pick a public username (shown on every post, not
  your Apple ID name), accept the forums agreement, and save the profile page. On
  2026-10-31 a hidden lease tab got stuck on the profile step: "Get started" opened a
  blank page and "Remind me later" returned 401, and the hidden tab's forum session read
  signed out while Matt's visible tab read signed in. One click on Get started in a
  VISIBLE tab worked. The earlier clicks were script clicks, not trusted input. Use
  `bb-click` (trusted) first; if it still shows blank/401, that step needs a visible tab:
  `bb-click --visible --matt-ok <owner> "Get started"` once he says take over.
- **Signing over SSH on the mini fails** with `errSecInternalComponent` (locked login
  keychain). Let automatic signing there register the bundle ID and capability, then
  sign on a Mac with an unlocked keychain using a manual profile made through the ASC API.

## Google Play Console

- **Replying to a review (verified 2026-10-23, hidden lease works):** the Play service
  account is read-only for replies, so use the logged-in browser. A cold
  `/console/u/0/developers` shows an account picker (`material-select-item`, click it).
  Reviews live at `/console/u/0/developers/<devId>/app/<appId>/user-feedback/reviews`.
  Each `<review>` element (author in `.author-display-name`) has an always-open textarea
  in `<review-reply>` (350-char limit). Set it with the native `HTMLTextAreaElement` value
  setter plus `input`/`change` events; the counter updates. The **Publish reply** and
  Discard buttons only render after the textarea gets focus: call `ta.focus()`, dispatch
  `focus` + bubbling `focusin`, and `ta.click()`, then `button.click()` on "Publish reply".
  Success: the block shows "Edit reply" with the text; reload and read it back to confirm.
  **Read-back trap (2026-11-04):** a reload a few seconds after Publish can still show the empty
  textarea and "0 / 350" even though the reply posted. Do NOT post again; open a fresh lease, wait
  ~20s and look for "Edit reply". The textarea disappears once a reply exists, so `review-reply
  textarea` missing on a later visit means it is already answered. App list:
  `/developers/<devId>/app-list` (the developer home does not link apps by name).

## Chat assistants (Grok, ChatGPT, Gemini, DeepSeek)

- **One tab per job, reused across steps:** to post into a chat the human already has open
  (Grok, ChatGPT, etc.), don't open a fresh lease copy for every retry. Keep one lease open
  across type → submit → read-back, and debug inside it. On 10/25 a sender opened the same
  Grok conversation 5 times in 3 minutes (3 visible), and its scripted typing was mistaken
  for human input.
- **Submitting:** `form.requestSubmit()` worked in a hidden tab for Grok and ChatGPT where
  an Enter keypress and a mouse press at the button's coordinates did nothing. Gemini
  needed a dispatched click on its Send button. DeepSeek's send is the empty-text
  `div.ds-button--primary`.
- **Gemini (2026-10-25):** type with `document.execCommand('insertText', ...)` into
  `rich-textarea .ql-editor` after `focus()` (assigning `innerHTML` throws: the page enforces
  Trusted Types). A plain `click()` on "Send message" DOES send, even when the hidden tab's URL
  and `message-content` look unchanged for a while. Never resend on "no reply yet": check the
  sidebar for a new chat title first. One job resent 3 times and made 3 chats. Poll for the
  answer every 10-15s, not every 4s, and give up after a few minutes instead of looping.

- **Asking questions in a private chat from one hidden lease (verified 2026-10-29, ai-shelf job).**
  Fresh chat URLs: ChatGPT `chatgpt.com/?temporary-chat=true`, Claude `claude.ai/new?incognito`,
  Grok `grok.com/c#private`; Gemini needs a `button[aria-label="Temporary chat"]` click; Perplexity
  works logged out. Type with `focus()` + `execCommand('insertText')` into `.ProseMirror` (ChatGPT,
  Claude, Grok), `rich-textarea .ql-editor` (Gemini), `#ask-input` (Perplexity). Send by clicking
  `button[aria-label="Send"]` / `"Send message"` / `"Submit"` / `button[type=submit]` (Grok).
  Answer finished = no Stop button (Claude: no `[data-is-streaming="true"]`) and the answer text
  unchanged across two polls 10s apart. Answer text lives in `[data-dil-message-id]` (ChatGPT, the old
  `data-message-author-role` is gone), `model-response message-content`, `.prose`,
  `.standard-markdown` (Claude; `.font-claude-response` is only a CSS variable now) and
  `.response-content-markdown` (Grok; it matches the user's own bubble too, so drop the element whose
  text equals the question). Citations: ChatGPT shows favicon pills (`img[src*="favicons?domain="]`,
  domain only); Gemini's chips have no href, the URL is base64 inside the `jslog` attribute after
  `BardVeMetadataKey:`; Perplexity's full list appears after clicking the "Sources" button. Free Grok
  has a weekly cap ("You've hit your weekly limit"): read the page for it instead of waiting out a timeout.
- **Perplexity signup and test-chat cleanup (verified 2026-10-29, hidden lease):** logged out, Perplexity answers every
  question with "Sign up and repeat your request." "Continue with Google" navigates the same tab (no popup) to Google's
  account chooser; click `[data-identifier="<email>"]`, then the consent page's "Continue" button. Onboarding is "Get started",
  then a paid-plan page with no free button: `button[aria-label=Close]` declines it and lands on Free plan; dismiss the
  Computer promo with "Maybe later". Deleting a stray chat: Grok `DELETE /rest/app-chat/conversations/soft/<id>` from the
  logged-in tab (list via `/rest/app-chat/conversations`, read the prompt via `load-responses`); Gemini sidebar
  `More options for <title>` → `[data-test-id=delete-button]` → the dialog's Delete.

## OAuth sign-in and news submission sites

- **GitHub "Authorize" button stays disabled in a hidden tab.** GitHub's OAuth page keeps
  the Authorize button disabled until the page looks visible (anti-clickjacking). In the
  same CDP session, call `Emulation.setFocusEmulationEnabled` (enabled: true), wait a
  couple of seconds, then `button.click()`; it enables and the redirect completes
  (verified 2026-10-25).
- **Changelog News (`changelog.com/news/submit`, verified 2026-10-25):** sign-in is
  "via GitHub" (`/auth/github`) or an email magic link. A first GitHub sign-in lands on
  `/join` with name and handle prefilled; it needs an email, and its Turnstile token was
  already filled in the hidden tab. Joining sends a confirmation link (`/in/<hex>`) that
  must be opened before you are signed in. Only Changelog News newsletter subscribers can
  submit: the form bounces to "You must subscribe" until you click Subscribe on the News
  row at `/~` (a data-method POST link, `/~/subscribe?id=16`). The form is URL, Title,
  and "What's interesting about it?" (Markdown, no length limit); `form.requestSubmit()`
  works, and success redirects home with "We received your submission!".

## Application forms (Microsoft Forms and similar)

- **Read the whole form before filling anything (verified 2026-10-25).** Microsoft Forms
  short links (`forms.office.com/r/<id>`) open in a hidden lease with no sign-in and the
  full question list is in `document.body.innerText`. Dump it first and check every
  question against the approved answers; if one needs a fact or a judgment call nobody
  approved (funding history, team, personal details), stop and ask before typing, so a
  half-filled form is never left behind.
- **Multi-step jobs need one lease held open.** Each `with lease(...)` releases on exit,
  and reopening the same site with the same owner is refused after two tries. For a job
  with many steps, run one small holder process that keeps the lease and takes commands
  over a localhost port, then shut it down when the job ends.
- **Microsoft Forms filling (verified 2026-10-25, hidden lease):** each question is a
  `[data-automation-id=questionItem]`. Single-line inputs have NO `type` attribute, so
  `input[type=text]` matches nothing; select `textarea, input:not([type=radio])`. The
  native value setter plus bubbling `input`/`change` events sticks (React state takes
  it). Radios and the agree box are `input[type=radio]`, so `.click()` them. Read every
  field back, then `.click()` the Submit button; the page swaps in place to the form's
  thank-you text (the URL stays the same).

## OAuth popups and custom form widgets

- **An OAuth popup is reachable from the lease that opened it (verified 2026-10-25,
  claude.com Claude for Open Source form).** `window.open` from a leased tab makes a new
  page target with `openerId` set to your tab. `Target.getTargets` on your own session
  lists it, but the broker refuses a direct `/devtools/page/<id>` socket to it. Drive it
  without leaving the broker: `Target.attachToTarget` (flatten: false), then
  `Target.sendMessageToTarget` with `Emulation.setFocusEmulationEnabled` and, a few
  seconds later, a `Runtime.evaluate` (`userGesture: true`) that clicks the GitHub
  "Authorize" button. Replies come back as events, so confirm by watching the popup
  vanish from `Target.getTargets` and the opener page change.
- **A required field you can't see means a widget still wants a click.** HubSpot forms
  with a custom "connect" block keep required inputs hidden (`github_profile`,
  `repository_url`) until the widget finishes. Submit then fails silently, with no error
  text, because the browser can't focus the hidden invalid fields. Run
  `form.checkValidity()` and list `[...form.elements].filter(e => !e.checkValidity())`
  before you submit. On claude.com, picking the repo in the `<select>` wasn't enough;
  the "Use this repository" button is what filled the hidden fields and the verification
  token. Run IIFEs in repeated `Runtime.evaluate` calls: a top-level `const` from an
  earlier call throws on redeclaration and returns nothing.

## Getting a debug port onto an already-running Brave on Windows

- **`MainWindowHandle` finds only one window per process, so a close loop over
  `Get-Process brave` misses the rest (verified 2026-10-26).** Every Brave window belongs
  to the same browser pid, and .NET reports a single "main" handle for it. Posting
  `WM_CLOSE` to that one handle shuts one window and leaves the browser alive, so the
  relaunch is skipped and you learn nothing. Enumerate the windows yourself:
  `EnumWindows` + `IsWindowVisible` + `GetWindowThreadProcessId`, keep the handles whose
  pid is in `(Get-Process brave).Id`, and `PostMessage WM_CLOSE` to each. Then poll until
  `Get-Process brave` is empty before relaunching. Never `Stop-Process` — a killed
  Chromium does not write its session file and the tabs are gone for good.
- **`--restore-last-session` brings back ordinary windows but not `--app=` windows.** A
  site installed as an app window has no entry in the restored session, so after the
  relaunch you have to start it again yourself with `--app=<url>`. Know the app URL
  *before* you close anything; there is no way to read it back once the window is gone.
- **`Start-Process brave` immediately after the last process exits can no-op.** The
  profile lock takes a moment to clear. If CDP never answers, just run the same
  `Start-Process` again a few seconds later rather than adding force-kill logic.

## Etsy listing editor

- **Match variation rows by text, never by input id (verified 2026-10-26).** The editor
  regenerates `variation-quantity-<uuid>` ids on every render, so an id captured before a
  reload is dead. Find the quantity inputs with `/quant/i` against
  `id + name + aria-label`, then read `closest('tr, [role=row], li, div[class*=row]')`
  for the row text.
- **Sizes read as `"L US letter"`, so `/\bL US letter/` isolates Large.** The word
  boundary excludes `XL US letter` (the L is preceded by `X`), and `2X US letter` has no
  L at all. Matching a bare `/L/` silently zeroes XL too.
- **The save button is labelled "Publish changes", not "Save".** A generic
  `/^(save|update)/i` sweep finds nothing and the edit is lost on close. After clicking,
  the editor navigates to the listings index — treat that redirect as the success signal,
  then reopen the editor and re-read the rows to confirm the quantities stuck.
- **Scroll the whole page before reading.** Variation rows are lazy-mounted; a tab that
  was never scrolled reports zero quantity inputs.

## Yahoo Mail (the 2026 "novation" UI)

- **Drive the tab bb-show already put up with `/lease` using the SAME owner and the SAME
  url.** The proxy answers `/adopt` with 410 — agents only ever get tabs the broker made —
  and `/lease` with no url opens a hidden second copy, then closes the shown one when it
  releases. `/lease {"owner":"yahoo-inbox","url":"<the url bb-show got>","hidden":false}`
  returns `shared_with_shown_job: true`, i.e. that exact tab. Release with `close:false`.
- **None of the old `data-test-id` hooks exist.** There is no `selectall-checkbox` and no
  `toolbar-mark-as-read`. Each row is `[data-test-id="message-list-item"]` holding an
  unlabelled `span[role=checkbox]`; selecting any row makes the toolbar grow buttons whose
  only identity is an aria-label: `Mark 44 selected messages as read`. Match
  `/^mark\b.*\bas read$/` on the label and exclude anything containing `unread`, or the
  scorer lands on "Mark as unread".
- **`[data-test-id="unread-indicator"]` stays in the DOM after a row is read.** Counting it
  reports every row unread forever. An unread row's `innerText` starts with
  `Unread message`; the honest total is the page title's `(N unread)`.
- **Sweep the left-nav "Unread" view, not the tab strip.** Primary / Offers / Social /
  Newsletters each hide their own unread, and the strip items are not `[role=tab]`. The
  `Unread` nav link (`[data-test-id="menu-list-item-link"]`) lists all of them in one list,
  where select-all + mark-read empties it in one pass. Note it excludes Archive.
- **The message list is virtual.** Only what is scrolled into view is in the DOM, and of the
  two `virtual-list-container` elements only one actually scrolls — pick the one with
  `scrollHeight > clientHeight`. Loop select → mark → scroll until a sweep picks nothing.
- Script: `%APPDATA%\ineedhemp\_yahoo_markread.py` (`dry` to see the toolbar, `go` to clear).

## Hidden tabs: buttons that only work when the page thinks it is visible

Learned claiming a Lounge.ai profile through GitHub OAuth, 2026-10-30.

- **GitHub's "Authorize" button ships `disabled` and is re-enabled on a timer that never
  fires in a hidden tab.** `document.visibilityState === 'hidden'` throttles the timer, so
  the button stays dead forever and every click silently does nothing. Fix, right after the
  page loads: `Emulation.setFocusEmulationEnabled {enabled: true}` and
  `Page.setWebLifecycleState {state: "active"}`. The button went live in 1 second after that.
  Poll `button[name=authorize][value="1"].disabled` instead of sleeping blind.
- **Probe before you retry.** Two identical "click Authorize" attempts looked like a click
  problem; dumping `[...document.forms]` with `disabled` on every element showed the real
  cause in one pass. Dump the form, do not re-click.
- **Click with `Input.dispatchMouseEvent`, not `el.click()`, on anything guarded.** Scroll
  the element in, take `getBoundingClientRect()`, then press and release at its centre.
- **Type with `Input.insertText` after a real click, never `el.value = x`.** React forms
  (Lounge is Next.js) ignore a value assignment. To replace existing text, send a real
  Ctrl+A first (`Input.dispatchKeyEvent` with `modifiers: 2`), then insert.
- **A hidden lease dies on release, `close:false` or not** — the proxy's `/release` always
  calls `close()` unless the tab is a shown job tab. So a multi-step flow (OAuth hop,
  wizard) must run inside ONE lease, in one script. Splitting the steps across runs lands
  every later step on a fresh `about:blank`. Server-persisted wizard steps are the exception:
  those can be resumed by leasing the step URL again.

## USPS tracking: "Text & Email Updates" signup (2026-11-02)

Signing Matt up for scan alerts on a stalled package. No login needed — but a real
browser is.

- **`tools.usps.com` 403s every scripted HTTP client.** `urllib`/`requests` with a normal
  User-Agent gets `HTTP Error 403: Forbidden` from their bot protection. There is no API
  for this. It has to be a broker tab.
- **Open the drawer first:** `bb-click <owner> "Text & Email Updates"` (an `a.collapsed.triggerDrawer`).
  The fields do not exist in the DOM until it is open.
- **The submit button is `#teuButton_0`, labelled "Get Updates".** `click_trusted("Submit")`
  raises `nothing visible matches 'Submit'`. There IS a `#crossSellSubmit` reading "Submit"
  on the page — that one belongs to the Informed Delivery cross-sell banner and is the
  wrong button. Target `#teuButton_0` by id.
- **There is no `<form>` element.** `closest('form')` returns null, so `form.requestSubmit()`
  is not available; the button is the only way.
- **Field ids, all suffixed `_0`:** `emailFuture_0` (expected delivery), `emailDnd_0` (day of
  delivery), `emailOA_0` (all other activity) — those three are the complete set of email
  checkboxes. Then `emailUpdate_name1_0` (name), `emailUpdate_email1_0` (email),
  `agreedTextUpdates_0` (terms). The text/SMS twins are `textFuture_0` / `textOA_0` /
  `textUpdatePhoneNumber_0`; leave them alone unless a phone number is wanted.
- **Name, email and terms are `display:none` until an email checkbox is ticked.** Tick the
  boxes with a real `.click()` first, wait ~2s, then set the text fields.
- **Scope any field dump.** The page carries three global-header search inputs
  (`#global-header--search-*`) that swamp an unfiltered `querySelectorAll('input')`, and
  their labels mis-resolve to `*First Name`.
- **Confirmation to check for:** the drawer is replaced by "Confirmation - We Received Your
  Request" plus "Your updates will be sent to: <email>". Screenshot it; the page does not
  navigate, so URL and title are unchanged and only ~21 DOM mutations report.
- Fill and submit must share ONE lease, per the hidden-lease rule above.

## Etsy listing editor: toast blocks Publish (2026-11-02)
The `.wt-toast` "attribute suggestions" toast covers "Publish changes" and won't close via its button. Hide it with `style.display='none'`, then trusted-click Publish, then reopen the editor to confirm the value stuck.
## Reddit: messaging a subreddit's mods (2026-11-03)
- old.reddit `/api/compose` with `to=/r/Sub` returns 404 now, and the oauth `/api/mod/conversations` with the session token_v2 returns 403 MOD_REQUIRED.
- New-reddit `/message/compose/?to=/r/Sub` in a HIDDEN tab: setting the faceplate inputs and sending CDP key events fills the text, but Send stays disabled (likely the reCAPTCHA gate). Do not loop; it needs the visible tab with Matt's OK, or skip it.
- Filtered (`automod_filtered`) posts often clear on their own in minutes: re-check `/api/info.json?id=t3_...` before asking the mods anything.

## LinkedIn native video: hidden lease now fails (2026-11-03)
- Hidden lease without focus emulation: clicking "Media" leaves the Editor stuck on "Loading" and no file input appears. Call `Emulation.setFocusEmulationEnabled` then reload before clicking Media; the input then shows up.
- Even with that, Post from a HIDDEN tab ended in the toast "We encountered a problem sharing your post." twice (3 MB H.264 mp4, nothing posted). The same script with `lease(..., hidden=False)` on the idle mini posted at once and the toast link appeared. Video posts: use a visible lease on an idle machine (10+ idle minutes) from the start.
- **Update 2026-11-21:** a hidden lease posted a 54 MB native video fine again: `Emulation.setFocusEmulationEnabled`, `Page.setWebLifecycleState active`, reload the composer URL, then Media, Next, text, Post; the toast link came back and the post page read back text + video. Try hidden first; fall back to visible only on the "problem sharing" toast.
- Script: mini `~/Scripts/ccl-launch/li_post.py` (dry run by default, `--post` posts, reads back text and video on the post page).

## Google Cloud console: enabling an API (2026-11-03)
- Hidden lease works, account 0 (`&authuser=0`) owns the Search Console service account's project. Open `https://console.cloud.google.com/apis/library/<service>.googleapis.com?project=<number>&authuser=0`.
- The console silently rewrites a project NUMBER to its project ID in the URL (894149772774 became `stalwart-city-437023-m3`, "My First Project"). That is the same project, not a wrong account; check the key file's `project_id` before trying other accounts.
- Call `tab.wake()` first, then `click_trusted("Enable")` (a real `<button>` about 68x32 near x 242, y 361 in a 1280 wide tab). Success: the URL moves to `/apis/api/<service>/metrics` within about 5 s. The API worked for the service account a minute later.
- Used for Site Verification + Search Console on a GitHub Pages subpath: FILE method works for a URL-prefix property under `/repo/` (MkDocs copies `docs/googleXXXX.html` as-is). Script: mini `~/Scripts/gsc-ccl/` (`enable_api.py`, `gsc_ccl.py token|verify|add|sitemap|owner|status`).
- Adding `matt@ineedhemp.com` as a webResource owner is stored as `divinetribe@ineedhemp.com` (alias of the same Workspace user).

## Elementor contact forms (hightimes.com, 2026-11-03)
A trusted mouse click on the submit button fires no request in a hidden or visible broker tab (invisible reCAPTCHA hook never runs from the click). Set field values with the native value setter + input/change events, then call `form.requestSubmit()`. Elementor posts to `/wp-admin/admin-ajax.php` and shows `.elementor-message-success`. Hook XHR to read the JSON response as proof. Script: ~/Scripts/mu-press/ht_submit.py.

## Forms with a picture captcha (Jotform + hCaptcha, ganjapreneur, 2026-11-03)
Solve it for the owner with `bb-captcha` when the form is theirs and the page is open in one quiet session; if that fails, build a prefilled URL (Jotform: `?yourName[first]=..&yourEmail=..&yourMessage=..`, field name minus the `qN_` prefix), check the values in a hidden tab without submitting, and hand over the link; it takes about 10 s on a phone.

## Required phone on cannabisbusinesstimes.com contact form
Submit stays `disabled` until every field incl. phone is filled; use the shop's public number from ineedhemp.com/contact-us.

## porkbun.com — domain transfer in (2026-11-22)
- Login is two steps with a Pork Captcha checkbox between them: fill username, the human ticks "I'm not a robot" and Continue, then fill `#loginPassword`, click "Log in". A new device gets an emailed one-time code: field `#twoFactorLoginCodeEmailNoCookie`, then "Log in" again.
- The transfer form ignores script clicks: use `bb-form` for `#transferDomain` / `#transferAuthCode` and a trusted `bb-click "Submit"`, then "Add Transfers to Cart".
- `#transferProcessSetupDns` ("Pause my transfer until I've set up DNS here") is CHECKED by default. Untick it when the domain keeps its outside nameservers, or the transfer sits paused.
- Checkout: tick `#tosAgreement`, pick "On File" payment, "Continue to Billing", then "Pay Now"; success URL is /checkout/success/<order>.

## Facebook personal post composer is a full page now (2026-11-21)
- Clicking "What's on your mind, Matt?" opens a full-page "Create post" editor, not a `div[role=dialog]`. Look for `input[type=file]` anywhere on the page (no dialog scope); the drop zone reads "Add photos or videos". It has an "Add AI label" switch, so turn it on for videos with AI shots.
- The broker blocks a third open of facebook.com in 5 minutes. Do the whole job in ONE lease, and check the page with a screenshot BEFORE retrying. Script: mini ~/Scripts/fb-post/herc_post.py (gated on a go file).
- 11/21 lesson: a script checked `document.querySelector('video')` to prove the upload, but a story video elsewhere on the page matched, so it posted a LINK post with no video (Matt trashed it). Prove the upload ONLY by the composer's own "Uploaded media" block showing the file name, and check again right before Post. Close tag suggestions with Escape before each Enter, or "#History" becomes "#historyfacts".
- 11/21 WORKING Facebook video recipe (~/Scripts/fb-post/herc_post.py): patch HTMLInputElement.prototype.click/showPicker to stash the file input in window.__fi, trusted-click "Add photos or videos", then DOM.setFileInputFiles on window.__fi's objectId. The composer turns into "Create reel"; prove the attach by "Uploaded media" plus the video's duration (e.g. 2:13), NOT the file name, which isn't shown. Type the caption into "Describe your reel..." and press Escape before each Enter. After Post it takes minutes to process; verify on /<profile>/reels/.

## Login and captcha pages: quiet mode (2026-11-23)
- On the ineedhemp.com wp-login hCaptcha, one `bb-click` per point reconnected, screenshotted before and after, and flipped focus emulation each time (~4 s a click): the page flashed on Matt's screen, the mouse teleported, hCaptcha turned down a right answer, and bb-click said "nothing changed" for clicks that worked inside the cross-origin captcha frame.
- Now: `bb-click` goes quiet on its own on login URLs and pages with an hCaptcha / reCAPTCHA / Turnstile frame (no screenshots, no focus flips, curved mouse path, every frame watched). Multi-step jobs: `bb-session <owner> 'click:x,y' 'type:@file' 'key:Enter'` holds ONE connection. Python: `from quiet import quiet; with quiet(owner) as s: s.click(x, y)`.
- Captchas on Matt's own pages are solved for him (he keeps them; the agent is his hands): `bb-captcha <owner> checkbox`, then `shot` (read the PNG), `click img:x,y ...` or `t4` for tile 4, `drag P1 P2` for drag-to-outline, `submit`. "another round" = shot again. Tested on accounts.hcaptcha.com/demo in a hidden lease: cleared 2 of 2 runs on the first try (two rounds each).
- A captcha moving focus into its challenge iframe no longer reads as human input for 8 s after the agent's own input (proxy FRAME_ECHO), so the next click is not blocked.
## LinkedIn — sending a DM in an existing thread (2026-11-24, verified)

Composer: `div.msg-form__contenteditable[contenteditable='true']`.

**There is no Send button in the current UI.** Enumerating buttons inside `form.msg-form`
returns only Maximize, Attach image, Attach file, GIF, Emoji, and `msg-form__send-toggle`
("Open send options"). Matching a button by the word "send" clicks that toggle, which opens a
dropdown and sends nothing. `button.msg-form__send-button` does not exist.

**Enter sends.** Use Shift+Enter for line breaks inside the message, then a bare Enter to send.

Working sequence: goto thread URL, wait ~7s, click the composer, Control+A then Backspace to
clear any leftover draft (a closed tab can leave one), `keyboard.type` the first paragraph,
Shift+Enter twice, type the rest, read `box.inner_text()` back and assert it matches before
sending, Enter, wait ~6s, then confirm by reading the last `li.msg-s-message-list__event` and
checking it contains your text and shows as from Matt.

Reading a thread: the notification email only says "You have 1 new message", never the body.
Pull the thread URL out of the email and read
`li.msg-s-message-list__event` / `.msg-s-event-listitem` innerText. Run it on the MINI, not the
PC (PC Brave is down, broker answers 9222 but the browser behind it is unreachable) and not the
M5. Close the page in a `finally` block.

## Reddit image post: the reddit-post pipeline (verified 2026-11-27, mini, hidden windowless lease)
- Use `reddit-post` (mini `~/Scripts/reddit-post/reddit-post`, on PATH): `reddit-post --sub X --title "..." --image file.png [--nsfw] [--flair F] [--body "..."] [--dry-run]`, `reddit-post --delete ID [ID ...]`. 5/5 clean image posts on a private test sub before first real use.
- The 2026 Shreddit composer at `/r/<sub>/submit/?type=IMAGE` has NO Text / Images & Video tab row. The image control is the picture icon in the composer toolbar: the `post-composer-toolbar-button-image` element (aria-label "Image"). With `Page.setInterceptFileChooserDialog` on, a trusted click on it fires `Page.fileChooserOpened`; `DOM.setFileInputFiles(backendNodeId)` on that node uploads and flips the hidden `input[name=type]` to IMAGE and enables the `IMAGE|VIDEO` fieldset by itself. The failed 11/27 tries (files set straight on `r-post-media-input`, type field flipped by hand) sent CreatePost with no image; the toolbar button path has not missed once.
- Upload done = `r-post-media-input` shadow text has no "Uploading" and `.value` holds a `mediaId`; the preview is a visible `blob:` img (1280 px natural width) in the form. Hidden tabs still need `Emulation.setFocusEmulationEnabled` + `Page.setWebLifecycleState active` first.
- Title: trusted click on `post-composer-title`'s shadow textarea, then `Input.insertText`, read `.value` back. NSFW: shown as an "NSFW" tag under the sub picker when the sub defaults to it; otherwise "Add tags", NSFW switch, Add.
- Safety gate that makes it deterministic: wrap `fetch`, and let the `"operation":"CreatePost"` request through only when `variables.input` has the exact title, `image.url` ending in the uploaded mediaId and `isNsfw:true` when asked; otherwise reject it (nothing posts). The response's `createSubredditPost.post.permalink` is the post; confirm with the read-only API (`/by_id/t3_<id>`: `post_hint` image / i.redd.it url, `over_18`).
- old.reddit `/submit` has only link/text tabs (no image upload), so it is not a path for image posts. Deleting: `/api/del` with the modhash from an old.reddit tab. Creating a private sub: old.reddit `/api/site_admin` (`type=private`) with the modhash works from a logged-in tab.

## Image generation in chat sites (verified 2026-12-05, treehouse wallpaper run)

- The windowless hidden Brave (`~/.hq-hidden-brave`, port 9233 broker) is signed out of ChatGPT, Gemini, Grok and Meta AI and the vault has no entries for them; Gemini there answers "Are you signed in?". Logged-in image work needs Matt's real Brave (BB_WINDOWLESS=0), which shows windows on his screen. Needs a login copy into the hidden profile to run fully hidden.
- ChatGPT: temporary chat refuses images; use a normal chat at chatgpt.com. Fetch the blob `<img>` (naturalWidth>600) as a data URL via Runtime.evaluate (1916x821 PNG).
- Gemini: send, wait for button "Download full size image", click it; file lands in ~/Downloads as Gemini_Generated_Image_*.jpeg (1584x672 for 21:9).
- Grok: private chat gives 1792x1008 (16:9 max, ignores 21:9); fetch `assets.grok.com/.../image.jpg` with credentials works. Fresh page still shows old images, so compare to the pre-send image count, or you save a stale one.
- Meta AI: real image is a signed fbcdn URL (2352x1008 webp, true 21:9), plain curl works. The composer is a prehydration textarea until hydrated; in a hidden tab a fresh `/` page often never hydrates (send does nothing, later "Discard prompt?" dialog hangs the tab). Opening an existing `/prompt/<id>` page works.

## Sign the windowless broker browser in by copying cookies (verified 2026-12-05)

- Read-only copy from Matt's real Brave to the windowless profile, no tab or window, values never printed: `Storage.getCookies` on the browser websocket of `:9229` (from `/json/version`), filter by domain, then `Storage.setCookies` on `:9230`. Script: `~/Scripts/browser-agent/tools/copy-cookies-to-windowless.py` (domains list at the top: google.com, meta.ai, facebook.com, meta.com, grok.com, x.ai). Then `lease()` with no env flags is logged in (Gemini, Grok, Meta all worked).
- Windowless tabs: run `Emulation.setFocusEmulationEnabled {enabled:true}` after each navigate. Meta AI hydrates only then (otherwise the composer is a 0x0 prehydration textarea and Send does nothing). Gemini's UI also looks stale in a hidden tab: a chat shows no image until you reload its `/app/<id>` URL with focus emulation, so open the chat by id and click "Download full size image" instead of polling.
- Meta AI loop: on a `/prompt/<id>` page click "New chat" (SPA), type into `div[data-testid=composer-input][contenteditable]`, click `button[aria-label=Send]`, poll for an `<img>` naturalWidth>1000 on a `/prompt/` URL, `curl` its fbcdn src (2352x1008 webp). An early 1140x750 image can be a different preview: re-open the prompt URL and take the 2352 one.
- Grok in a fresh page: no images present, so any image>300 after send is new; check md5s against the others.
- **X intent composer now opens as a dialog over the feed (2026-12-08):** `x.com/intent/post` shows the home feed's inline composer AND a `[role=dialog]` composer with the text. `document.querySelector('input[data-testid=fileInput]')` hits the feed's box, so the video went to the wrong composer. `_x_video_post.py` now scopes every selector to `[role=dialog]` first. Always check the screenshot shows the media INSIDE the box holding the text.
- **LinkedIn video over ~100 MB hangs on "Loading" in a hidden tab (2026-12-08):** a 150 MB mp4 never left the Editor's Loading state; a 37 MB re-encode (`-b:v 6M -maxrate 7M`, same picture) went through in 2 s. Re-encode big videos under ~50 MB before posting.

## Grok Imagine video, free tier (verified 2026-12-13, Jeremy harp statue)

- Copy cookies with tools/copy-cookies-to-windowless.py, then grok.com/imagine works in the windowless broker. One lease for the whole job.
- `button[aria-label=Video]`, upload with `DOM.setFileInputFiles` on `input[type=file]`. Options menus (pointerdown + click, then `[role=menuitemradio]`): `Video resolution` (480p free; 720p/1080p = paywall), `Video duration` (6/10/15s), `Video audio` (on by default; quoted lines are spoken).
- Prompt into `.tiptap.ProseMirror` with focus() + execCommand('insertText'), click `button[aria-label=Submit]`. 10s clip takes 15-25s.
- Video is a new post id: grab the new `<video>` src `assets.grok.com/.../generated/<id>/generated_video.mp4`, fetch with credentials from the tab.
- Extend: button with text "Extend", type prompt, `button[aria-label="Make video"]`; result is a new post with the whole longer video. Free cap = 30s per chain, then Extend disappears; the plain box then REGENERATES the last segment, so start a new chain from the last frame and join with ffmpeg.
- "You're 25% through your weekly limit" is only a notice; stop only on "hit your weekly limit". One 60s video (6 x 10s) used about a quarter of the free week.

### Asking chat sites for generated PICTURES (verified 2026-12-14, Mongol steppe wallpaper batch)

- **The windowless Brave starts signed out of everything.** `tools/copy-cookies-to-windowless.py`
  copies the logins from his Brave (9229) into it (9230); chatgpt.com / openai.com /
  oaiusercontent.com were added to its domain list that day, because without them Gemini worked
  and ChatGPT did not. Run it before any chat-site job or the first lease lands on a sign-in page.
- **Gemini serves generated pictures as `blob:` URLs.** `fetch(blob)` from the page throws
  "Failed to fetch", and curl can't see them at all. Draw the `<img>` into a canvas and
  `toDataURL('image/jpeg')` instead: blob: is same-origin so the canvas is not tainted. For
  ChatGPT and Grok the canvas IS tainted (cross-origin CDN) but `fetch(src)` works, so try
  canvas first, then fetch, then curl with `document.cookie`.
- **Grok: the bare `<textarea>` on grok.com is hidden and matches `querySelector` first.** Name the
  real composer `div.ProseMirror[aria-label="Message Grok"]`. grok.com also comes up as an empty
  shell sometimes (body text is only "Skip to main content"); one `tab.goto(url)` reload inside the
  SAME lease fixes it without tripping the two-opens-in-five-minutes guard. Poll for the composer
  for ~90s instead of typing after a fixed sleep: these are SPAs and 8 seconds is not enough.
- **Meta AI (www.meta.ai) could not be made to send.** No send button matched, `form.requestSubmit()`
  found no form, and a dispatched Enter key did nothing; its composer kept the text and no picture
  ever came back. Five prompts were moved to Gemini instead. Do not budget on Meta for images until
  someone works its composer out.
- **ChatGPT caps image generation fast** — 2 pictures, then every later prompt returns no image.
  Plan on topping up from whichever site is still giving.
- **Filter what you scrape.** Meta AI's 800x800 animated loading spinner was saved as a wallpaper.
  Require naturalWidth >= 1000 and skip srcs matching spinner|loading|placeholder|avatar|icon|logo.
  After the first hit, wait ~8s and re-scan: a low-res placeholder can swap to the full picture.
