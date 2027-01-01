![NumIntel](assets/banner.png)

NumIntel is a Linux command-line tool that shows phone number details and builds reports.

## Features
- Single and bulk lookup (parallel, resumable)
- File picker and drag-and-drop
- Country, region, carrier, line type, time zone
- Cache and history
- CSV, Excel, HTML and PDF reports with filters
- Works offline; Numverify and Twilio keys are optional

## Install
```bash
sudo apt install pipx git zenity python3-tk
pipx ensurepath
pipx install git+https://github.com/YOUR_USERNAME/numintel.git
```
Open a new terminal and run `numintel`.

## Usage
```bash
numintel                              # menu
numintel -n +919876543210             # one number
numintel -f list.txt --export all     # bulk
numintel -f list.txt --country India --export pdf
```

![Example output](assets/demo.svg)

See the [user guide](docs/GUIDE.md).

## Responsible use
Only look up numbers you have a lawful reason to process, and follow privacy laws such as India's DPDP Act or the GDPR.
NumIntel does **not** find owner names or live locations. Region and carrier come from numbering data and can be outdated.

## License
[MIT](LICENSE)
