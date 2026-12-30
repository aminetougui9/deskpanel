# DeskPanel

Turn a spare Android phone into a touch panel for your Windows PC, over your own Wi-Fi.

![The panel in landscape, with sample data](docs/panel-landscape.png)

- Your own shortcuts: open apps, websites, files and folders, press key combinations, or lock the PC
- Six templates, including one with your own background picture
- A settings page, so there is no code to edit
- Song title, playback controls and a volume slider
- Clock, weather and your next calendar events
- An Android app that runs full screen and keeps the display on, or any phone browser

No account and no cloud service. The phone talks directly to your PC.

## Set up the PC

1. Install [Python](https://www.python.org/downloads/) 3.10 or newer and tick **Add python.exe to PATH**.
2. Download this repository (**Code > Download ZIP**) and extract it.
3. Open the `pc` folder and double-click `start.bat`. The first start takes a few minutes.
4. If Windows Firewall asks, allow **Private networks** only.

A page with a pairing code opens in your browser. You can return to it at `http://127.0.0.1:8770/pair`.

## Set up the phone

**With the app:** install `DeskPanel.apk` from the Releases page (Android 5.0 or newer), then scan the pairing code.

**Without the app:** scan the code with the phone's camera and open the link in Chrome.

The phone and the PC must be on the same Wi-Fi.

<img src="docs/app-pairing.png" width="240" alt="The app's pairing screen"> <img src="docs/panel-portrait.png" width="240" alt="The panel in portrait, with sample data">

## Make it yours

Double-click **Settings** in the `pc` folder, or open `http://127.0.0.1:8770/edit` on the PC. You can:

- Add, edit, reorder and delete shortcuts. Each one can open a website, app, file or folder, press a keyboard shortcut, lock the PC or turn its screen off.
- Choose one of six templates: Classic, Daylight, Button deck, Music, Night clock, or your own photo.
- Set your city, clock format and calendar link.

The phone updates within about 10 seconds.

You can also open the settings from a paired phone with the gear button. A phone can add websites, installed apps and common keyboard shortcuts. Files, folders, other key combinations and the calendar link can only be set on the PC. To keep phones out of the settings, untick **Paired phones can change these settings** on the PC.

DeskPanel runs in the background, with an icon next to the Windows clock. Click it for the settings, or right-click it to pair a phone or stop DeskPanel. If something goes wrong, look in `deskpanel.log`.

![The settings page](docs/settings.png)

![The six templates](docs/templates.png)

## Change the code

| To change | Edit |
| --- | --- |
| Colors, sizes, templates | `pc/web/style.css` (each template is one block) |
| Icons | `pc/web/icons.js` |
| What the panel shows | `pc/web/index.html` and `pc/web/app.js` |
| What a shortcut can do | `pc/actions.py` |
| Weather, calendar, connections | `pc/server.py` |

After changing a file in `pc/web`, reload the panel. After changing a `.py` file, restart DeskPanel.

## Bluetooth (new, needs the Android app 1.1)

Use this where there is no Wi-Fi. It is slower, and it is still experimental.

1. Pair the phone and the PC in their normal Bluetooth settings.
2. In the app, scan the DeskPanel code once if you have not already.
3. Press Back on the phone, choose **Switch to Bluetooth**, and pick the PC.

The settings page on the PC shows whether Bluetooth is ready.

## Security

- The phone can only trigger the buttons set up on the PC. It can't send other commands.
- A paired phone can change the settings within the limits above. You can turn that off on the PC.
- Every request needs the key from the pairing code.
- **Wi-Fi traffic is not encrypted.** Someone on the same Wi-Fi could capture the key, so use it only on a network you trust.
- Never share `config.json` (it can contain your calendar link) or `pairing-key.txt`. To unpair every phone, delete `pairing-key.txt` and restart.
- Weather comes from [Open-Meteo](https://open-meteo.com), which receives your city.

## Limits

- Windows only. It has been used on one PC with one Galaxy S23 Ultra and one other phone, so expect rough edges.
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
