# DeskPanel

Turn a spare Android phone into a touch panel for your Windows PC, over your own Wi-Fi.

![The panel in landscape, with sample data](docs/panel-landscape.png)

- 12 shortcut buttons that open apps and websites, press key combinations, or lock the PC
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

The first start creates `pc/config.json`. Edit it with Notepad, and the phone updates within about 10 seconds.

| Setting | What it does |
| --- | --- |
| `open` | Opens a website, app, file or folder. Write paths with `/`, like `C:/Users/me/Documents` |
| `keys` | Presses a shortcut, such as `ctrl+shift+m` |
| `system` | `lock` or `screen_off` |
| `icon` | globe, chat, folder, music, note, calc, crop, desktop, windows, sliders, moon, lock or app |
| `city` | The city for the weather |
| `calendar_url` | A private iCal link, such as Google Calendar's "Secret address in iCal format" |
| `pc_address` | Your PC's Wi-Fi address, only if the pairing code shows the wrong one |

## Security

- The phone can only trigger the buttons set up on the PC. It can't send other commands.
- Every request needs the key from the pairing code.
- **Traffic is not encrypted.** Someone on the same Wi-Fi could capture the key, so use it only on a network you trust.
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
