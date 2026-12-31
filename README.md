# DeskPanel

Turn a phone into a touch panel for your Windows PC or Mac, over your own Wi-Fi.

**[Download DeskPanel](https://aminetougui9.github.io/deskpanel/)** for Windows, Mac and Android, with steps for iPhone.

![The panel in landscape, with sample data](docs/panel-landscape.png)

- Your own shortcuts: open apps, websites, files and folders, press key combinations, or lock the PC
- Six templates, including one with your own background picture
- A settings page, so there is no code to edit
- Song title, playback controls and a volume slider
- Clock, weather and your next calendar events
- An Android app that runs full screen and keeps the display on, or any phone browser

No account and no cloud service. The phone talks directly to your PC.

## Set up the PC

1. Download **[DeskPanel-Setup.exe](https://github.com/aminetougui9/deskpanel/releases/latest/download/DeskPanel-Setup.exe)** and open it. It needs 64-bit Windows 10 or 11.
2. Windows may say it doesn't recognize the app, because the installer isn't signed. If you downloaded it from this page, click **More info**, then **Run anyway**.
3. If Windows Firewall asks, allow **Private networks** only.

DeskPanel opens and shows a pairing code. To see it again, right-click the DeskPanel icon next to the clock and choose **Pair a phone**.

To update, run the newer installer. Your settings are kept.

### On a Mac

1. Download **[DeskPanel-Mac.dmg](https://github.com/aminetougui9/deskpanel/releases/latest/download/DeskPanel-Mac.dmg)**, open it and drag DeskPanel into Applications. It needs macOS 12 or later, on Intel or Apple silicon.
2. Open DeskPanel. macOS blocks it the first time, because the app isn't registered with Apple. If you downloaded it from this page, go to **System Settings > Privacy & Security** and click **Open Anyway**.
3. Allow the permissions you want: **Automation** for song titles and music buttons, **Accessibility** for keyboard shortcuts. macOS may ask again after an update.

DeskPanel stays in the menu bar at the top of the screen. Song titles show with Spotify and Apple Music only, because macOS hides other players. To open it at login, tick the box in its settings.

## Set up the phone

**With the app:** install `DeskPanel.apk` from the Releases page (Android 5.0 or newer), then scan the pairing code.

**Without the app:** scan the code with the phone's camera and open the link in Chrome.

The phone and the PC must be on the same Wi-Fi.

<img src="docs/app-pairing.png" width="240" alt="The app's pairing screen"> <img src="docs/panel-portrait.png" width="240" alt="The panel in portrait, with sample data">

## Make it yours

Click the DeskPanel icon next to the Windows clock, or open `http://127.0.0.1:8770/edit` on the PC. You can:

- Add, edit, reorder and delete shortcuts. Each one can open a website, app, file or folder, press a keyboard shortcut, lock the PC or turn its screen off.
- Choose one of six templates: Classic, Daylight, Button deck, Music, Night clock, or your own photo.
- Set your city, clock format and calendar link.

The phone updates within about 10 seconds.

You can also open the settings from a paired phone with the gear button. A phone can add websites, installed apps and common keyboard shortcuts. Files, folders, other key combinations and the calendar link can only be set on the PC. To keep phones out of the settings, untick **Paired phones can change these settings** on the PC.

DeskPanel runs in the background, with an icon next to the Windows clock. Right-click it to pair a phone or stop DeskPanel. Your settings and `deskpanel.log`, which records any problems, are in `%APPDATA%\DeskPanel`, or `~/Library/Application Support/DeskPanel` on a Mac.

![The settings page](docs/settings.png)

![The six templates](docs/templates.png)

## Change the code

| To change | Edit |
| --- | --- |
| Colors, sizes, templates | `pc/web/style.css` (each template is one block) |
| Icons | `pc/web/icons.js` |
| What the panel shows | `pc/web/index.html` and `pc/web/app.js` |
| What a shortcut can do | `pc/actions.py`, and `pc/mac.py` on a Mac |
| Weather, calendar, connections | `pc/server.py` |

To run your own copy, install [Python](https://www.python.org/downloads/) 3.10 or newer (tick **Add python.exe to PATH**) and open `pc/start.bat`. After changing a file in `pc/web`, reload the panel. After changing a `.py` file, restart DeskPanel.

Every change you push is built and tested on Windows and Mac by the files in `.github/workflows`.

## Security

- The phone can only trigger the buttons set up on the PC. It can't send other commands.
- A paired phone can change the settings within the limits above. You can turn that off on the PC.
- Every request needs the key from the pairing code.
- **Wi-Fi traffic is not encrypted.** Someone on the same Wi-Fi could capture the key, so use it only on a network you trust.
- Never share `config.json` (it can contain your calendar link) or `pairing-key.txt`. To unpair every phone, delete `pairing-key.txt` and restart.
- Weather comes from [Open-Meteo](https://open-meteo.com), which receives your city.

## Limits

- It is new and has been used by few people, so expect rough edges. The iPhone steps haven't been tested on a real iPhone yet.
- If your PC's address on the Wi-Fi changes, scan the pairing code again.

## Build the Android app

On Ubuntu or Debian, install the packages listed in `android/build.sh`, then run:

```bash
KEY_PASS=choose-a-password ./android/build.sh
```

## Credits

- Inspired by [PhoneBox](https://github.com/ersinkoc/phonebox), a much more complete project. DeskPanel shares no code with it.
- Built with help from Claude, Anthropic's AI assistant.
- QR scanning by [jsQR](https://github.com/cozmo/jsQR) (Apache 2.0).

DeskPanel is released under the [MIT license](LICENSE).
