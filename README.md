# SamsungFrameSync

Keep a Samsung Frame TV's Art Mode photos in step with a folder on your PC, without the
SmartThings app.

Put pictures in a folder. Once a day (or whenever you run it) FrameSync:

- uploads pictures that are new or changed,
- removes from the TV the pictures you deleted from the folder,
- sets the Art Mode slideshow to shuffle **My Photos** every 15 minutes (only if it isn't
  already, because setting it can flip the TV into Art Mode).

The slideshow covers everything in My Photos, including pictures you added earlier with
SmartThings.

It only ever deletes pictures it uploaded itself. Art Store pieces and anything you added
with SmartThings are never touched.

Tested on a 2022 Frame (QE43LS03B) from Windows 11.

## What you need

- A Samsung Frame TV on the same home network as the PC.
- Windows with Python 3.10 or newer (`py --version`).
- A PC that is on when the daily sync runs (default: noon).

## Set up

```powershell
cd C:\Source\Repos
git clone https://github.com/tyroneallen281/SamsungFrameSync.git
cd SamsungFrameSync
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Open `framesync.py` and check the settings at the top:

| Setting | Default | What it is |
|---|---|---|
| `TV_HOST` | `192.168.86.5` | The TV's IP address. On the TV: Settings → General → Network → Network Status → IP Settings. Give it a fixed address in your router so it doesn't change. |
| `FOLDER` | `C:\FrameArt` | The folder you manage. Created on first run. |
| `SHUFFLE` | `True` | `False` shows them in name order. |

## First run: pair with the TV

1. Turn the TV on to normal TV (one press of the power button if it's in Art Mode). The
   permission prompt often doesn't show while it's in Art Mode.
2. Run a dry run. It changes nothing, it only connects and lists what it would do:

   ```powershell
   .venv\Scripts\python framesync.py --dry-run
   ```

3. When the TV asks to allow **FrameSync**, choose **Allow**.

## Everyday use

Copy pictures into the folder, delete the ones you're tired of. That's it. The daily task
picks the changes up. To sync right now:

```powershell
.venv\Scripts\python framesync.py
```

**Slideshow speed:** 15 minutes per picture unless you pass `--minutes`. The TV only
accepts `3`, `15`, `60`, `720` (12 h), `1440` (1 day) or `10080` (7 days):

```powershell
.venv\Scripts\python framesync.py --minutes 60
```

The daily task uses 15. To change it there, add `--minutes 60` after `--wait` in the
task's argument below.

**Picture tips:** `.jpg` or `.png` only (iPhone `.heic` is skipped, the log says so).
3840×2160 (16:9) fills the screen; other shapes are uploaded as they are, with no mat,
and the TV fits them. Editing a file in place counts as a change: the old copy is removed and the new
one uploaded.

## Run it every day

Run once in PowerShell from the repo folder. It registers a task that runs at noon using
`pythonw` (no window). With `--wait`, if the TV is off it retries every hour, three tries.

```powershell
$dir = (Get-Location).Path
$act = New-ScheduledTaskAction -Execute "$dir\.venv\Scripts\pythonw.exe" -Argument "framesync.py --wait" -WorkingDirectory $dir
$trg = New-ScheduledTaskTrigger -Daily -At 12:00
$set = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 4)
Register-ScheduledTask -TaskName FrameSync -Action $act -Trigger $trg -Settings $set
```

It runs while you're signed in to Windows; `-StartWhenAvailable` catches up a missed noon,
and the 4-hour limit stops a run that hangs.
Run it now with `Start-ScheduledTask FrameSync`, remove it with
`Unregister-ScheduledTask FrameSync`.

## Files it keeps (not in git)

| File | What | If you delete it |
|---|---|---|
| `uploaded.json` | Which TV picture came from which file | FrameSync forgets what it uploaded: the next run uploads everything again as new copies, and the old copies stay on the TV until you remove them in SmartThings. **Keep it.** |
| `framesync.log` | What every run did, including errors | Nothing; it starts a new one. |
| `tv-token.txt` | Pairing token, if your TV issues one | You approve the prompt on the TV again. |

## Troubleshooting

| You see | Do this |
|---|---|
| `ms.channel.timeOut` | The TV showed an Allow prompt nobody accepted. Switch the TV out of Art Mode and run again. |
| No Allow prompt at all | TV: Settings → General → External Device Manager → Device Connection Manager. Set Access Notification to *First Time Only*; check Device List in case FrameSync is set to Deny. |
| `TV not reachable` / `timed out` | The TV is fully off or asleep, or its IP changed. Check `TV_HOST`. |
| `set_slideshow_status request failed with error number -7` | The TV refused the interval. `--minutes` only allows the values a 2022 Frame takes; other models may differ. |
| A run never finishes | The TV ignored a request and the library waits forever. The daily task is stopped after 4 hours; run by hand, press Ctrl+C. Note what it was doing in the log and open an issue. |
| A picture never shows up | Look in `framesync.log` for `upload failed` or `skipping`. |

## Limits

- One TV. For a second Frame, clone a second copy with its own `TV_HOST`.
- Samsung changes the Art Mode API with firmware updates; a TV update can break this until
  the `samsungtvws` library catches up.
- No phone app or web page: the folder is the interface.

## Develop

```powershell
.venv\Scripts\python test_framesync.py   # checks the upload/remove decisions
```

Built on [samsung-tv-ws-api](https://github.com/xchwarze/samsung-tv-ws-api) (`samsungtvws`).
