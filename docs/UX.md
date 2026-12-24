# UX guide: the phone app and the console

> Scaffold (v0.2.0): headings from order-checker's `docs/UX.md`. The rules that already apply are
> in CLAUDE.md (both console widths; Android screens at the phone's size).

## 1. Rules

### 1.1 Both apps

### 1.2 Phone app

### 1.3 Console

Adapted from order-checker's `docs/UX.md` §1.1 and §1.3 (its scanner-app and tray-size rules
left out).

- **Never colour alone.** A state also has a word: a flag's severity tag, *no contact 7 min ago*
  beside the grey van, *(watched)* and *reviewed* in a pin's tooltip.
- **Feedback stays out of the way.** Results and errors are inline lines or toasts; a modal only
  for a question that needs an answer.
- **Destructive or final actions ask first**, saying what they do (end a shift). Actions that
  are easy to undo act at once with a toast (disable or enable a phone, give a route).
- **One way to refresh: live data.** Live and its lists follow the WebSocket, and fetch again
  what a dropped connection missed; no refresh buttons.
- **One look per role:** the same role (a heading, a secondary line, a status) has the same size,
  weight and colour on every page; the roles and tokens are in CODE_RULES.md §2.4, and
  `lib/cssRules.test.ts` fails on a literal size or colour.
- **Every page works on desktop and phone.** Below 768 px (`useIsMobile`) tables become cards
  and controls stack; a page is checked at 390 px and at desktop width before it is done.
- **Size:** everything is drawn at one factor chosen in the account menu (Small, Medium, Large;
  `lib/tokens.ts`); a page sets no pixel sizes of its own (CODE_RULES.md §2.4).
- **Frozen lists:** a page with a list keeps its header, footer and the table's header row in
  place (`components/FrozenPage.vue`).
- **Maps on a phone** (below 768 px) are at most 45 % of the screen high (`MapView`'s
  `mobileHeight`, default `45vh`): a finger on the map pans it, so a taller map leaves no room to
  scroll the page. Pages give only their desktop height.

## 2. Phone app (`frontend/android`)

### 2.1 Setup

### 2.2 Shift

### 2.3 Route and checkpoints

### 2.4 Photos

### 2.5 Stop reasons

## 3. Console (`frontend/console`)

### 3.1 Live

### 3.2 Shifts and the shift page

### 3.3 Flags

### 3.4 Places

### 3.5 Routes

The fallback route editor (until order-checker builds routes; ROUTERS_DELTA round 1, Q1).

- **New route** or **Edit route** opens the editor beside the map (under it on a phone). Click
  the map to add a stop, or pick a known place; drag a numbered pin to move it (a moved pin
  stops being the place). ↑ ↓ reorder, ✕ removes; name and radius (20–500 m) per stop.
- Between stops: "↓ 1.9 km · 4 min to here"; under the list the total, with "estimate (straight
  line)" while the provider is the straight line.
- Clicking a route card shows it on the map. **Use today** gives it to every open shift; a card
  in use shows "In use today".
- Routes from order-checker carry an "order-checker" tag and "Edited in order-checker" instead of
  Edit and Delete.

### 3.6 Devices

- **Disable** acts at once (a toast; **Enable** undoes it). A disabled phone is hidden behind
  *Show disabled (n)* under the list, as order-checker's *Show revoked*. Phones are never deleted:
  their shifts and tracks stay (maintainer, 2026-12-24).

## 4. Open
