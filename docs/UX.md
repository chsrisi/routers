# UX guide: the phone app and the console

> Scaffold (v0.2.0): headings from order-checker's `docs/UX.md`. The rules that already apply are
> in CLAUDE.md (both console widths; Android screens at the phone's size).

## 1. Rules

### 1.1 Both apps

### 1.2 Phone app

### 1.3 Console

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

## 4. Open
