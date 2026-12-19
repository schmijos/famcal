# Partial refresh on the 7.3" (F) ACeP panel

Investigated 2026-12-19 with `pi/probe_partial.py`, filmed with `bin/dev film`, measured with `tools/compare.py`
(contrast = paper minus ink on each row's Monday chip, from straightened photos).

**Verdict: not usable.** The panel honours a partial window and flickers only inside it, but every partial refresh
fades everything outside the window, and a full refresh is the only way back.

## What the panel does

The window command is `0x83` with x, inclusive x end, y, exclusive y end (16 bit each, big endian) and `0x01`,
as in GxEPD2's GDEY073D46 driver, whose author calls partial refresh there "not usable" without saying why.

| Experiment | Flicker | Refresh | Outside the window, contrast row 1 → 5 (baseline ≈ 75–80) |
|---|---|---|---|
| window 160×80 mid-screen, only window data sent | window only | 31 s | 79, 72, 48, 25, 17 |
| same, full frame sent before the window | window only | 31 s | 73, 66, 48, 26, 17 |
| window 160×80 bottom-right | window only | 31 s | 74, 67, 48, 26, 18 |
| last `0x83` byte `0x00` instead of `0x01` | whole panel, noise and stripes | 31 s | destroyed |

- The window lands exactly where asked; flicker stays inside it (`window-middle-film.jpg`, one frame per second).
- The fading does not depend on the window's position or on what the RAM holds outside it: it grows from top to
  bottom over the whole panel (`before.jpg` vs `window-bottom-after.jpg`). Blue and yellow fade most (blue chips
  turn lavender, yellow turns greenish), black holds best.
- A partial refresh takes as long as a full one: the ACeP waveform runs its full ~31 s.
- `0x00` as the last byte is not UC8179's PT_SCAN ("window gates only"); it switches the window off and drives the
  whole panel from mismatched RAM.
- One full refresh restores the panel completely (contrast back to baseline after each experiment).

## Not tried

- Other `0x50` border/interval bytes (GxEPD2 uses `0xFF` on the Spectra 6 panel); unlikely to hold pixels outside.
- Custom waveforms (LUT): undocumented for this controller.

## Consequence for famcal

Avoid flicker by refreshing less, not partially: render, compare with the last shown image, and only refresh the
panel when something visible changed.
