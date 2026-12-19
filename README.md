# basketball_3pt

Phone-first 3-point contest. Five racks (corner, wing, top, wing, corner), five balls each with a 2-point money ball, one 30-second clock for all 25 shots (`CONFIG.timer.mode`: `total` or `per_rack`). Swipe up on the big meter and release in the sweet spot: too light is short, too far is long, sideways drift aims left or right. Easy colors the sweet spot; Normal shows it faintly and jitters it; Hard shows only a tick.

All tunables (racks, timer mode, sweet spot, difficulty windows) live in the `CONFIG` object in `index.html`.

## Run
Open `index.html` in a browser. No build, no outside loads.

## Test
`node --test` (plays full games through the logic block in `index.html`).

## Deployed
Sprint day 2026-12-18: `snapshots/2026-12-18 - 3-Point Contest.html` (public). Living version: `live/3-Point Contest.html`.
