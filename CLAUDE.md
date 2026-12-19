# famcal

Development loop: edit → `bin/check` → `bin/run` (look at tmp/famcal.png) → `/home/josua/Work/famcal/bin/dev loop`
→ Read the printed camera picture (straightened to 800×480, compare with tmp/famcal.png) → repeat.

- Camera or panel moved (picture skewed or cut)? `/home/josua/Work/famcal/bin/dev calibrate`.

- Call `bin/dev` by its absolute path, alone (no pipes, no `&&`): only that form is excluded from the sandbox.
- Use `UV_CACHE_DIR=$TMPDIR/uv-cache` for uv inside the sandbox.
- The panel refreshes in about 30 s; don't refresh it in a tight loop, check layout with `bin/run` first.
- Render only the seven palette inks without antialiasing (`draw.fontmode = "1"`), else the driver dithers.
