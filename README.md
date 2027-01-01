<p align="center">
  <img src="Img/NumIntel.png" alt="NumIntel Banner" width="70%">
</p>

# NumIntel

**Investigate. Enrich. Analyze.**

A Python-based OSINT tool for phone number lookup, providing
location and carrier details, line type information, and
WhatsApp and Telegram public-link checks. Supports both
single and bulk number searches.

---

## Features

- **Phone Number Lookup:** Retrieve information about phone numbers.
- **Location Details:** Identify the available country and regional information.
- **Carrier Identification:** Retrieve available network provider details.
- **Line Type Detection:** Identify the reported phone line type.
- **WhatsApp Check:** Check publicly accessible WhatsApp links.
- **Telegram Check:** Check publicly accessible Telegram links.
- **Single Lookup:** Investigate one phone number at a time.
- **Bulk Lookup:** Process multiple phone numbers from a file.

---

## Requirements

- Python 3.10 or higher
- Internet connection
- API credentials for supported lookup services

---

## Installation

pip install -r requirements.txt

## Usage

- Clone the Repository:
   git clone https://github.com/YR-h4cker/NumIntel.git
   cd NumIntel
   python NumIntel.py

## Configuration

NumIntel uses external API services for phone number intelligence and caller-name enrichment.

### Required API

**1. Numverify**
- Sign up: https://numverify.com/
- Generate your API Access Key.
- Add it to `NUMVERIFY_API_KEY` in `NumIntel.py`.

### Optional APIs

**2. Hiya**
- Website: https://www.hiya.com/
- Obtain API credentials if you have access to its phone lookup API.
- Add your key to `HIYA_API_KEY`.

**3. Twilio**
- Sign up: https://www.twilio.com/
- Obtain your Account SID and Auth Token.
- Add them to `TWILIO_SID` and `TWILIO_AUTH_TOKEN`.

### Add Your API Credentials

Update the API configuration section in `NumIntel.py`:

```python
NUMVERIFY_API_KEY = "YOUR_NUMVERIFY_API_KEY"
HIYA_API_KEY = "YOUR_HIYA_API_KEY"
TWILIO_SID = "YOUR_TWILIO_ACCOUNT_SID"
TWILIO_AUTH_TOKEN = "YOUR_TWILIO_AUTH_TOKEN"
```
## Disclaimer

NumIntel is developed for educational purposes,
OSINT research, and authorized security investigations.

Users are responsible for ensuring that their use
of this tool complies with applicable laws, privacy
requirements, and third-party service terms.

---

## License

See the LICENSE file for details.
