

\<p align="center">   \<img src="Img/NumIntel.png" alt="NumIntel Banner" width="70%"> \</p>

# NumIntel

**Investigate. Enrich. Analyze.**

A Python-based OSINT tool for phone number intelligence. Retrieve available country, location, carrier, and line type information, along with WhatsApp and Telegram public-link checks. Supports single and bulk lookups.

---

## Features

- **Phone Number Lookup:** Retrieve available phone number information.
- **Location & Carrier:** Identify country, regional location, and network provider.
- **Line Type Detection:** Identify the reported phone line type.
- **Caller Name Lookup:** Retrieve caller-name information when available through supported APIs.
- **WhatsApp & Telegram Checks:** Check publicly accessible phone-number links.
- **Bulk Lookup:** Process multiple phone numbers.

---

## Requirements

- Python 3.10+
- Internet connection
- Numverify API key
- Optional: Hiya and Twilio API credentials

---

## Installation

Clone the repository:

```bash
git clone https://github.com/YR-h4cker/NumIntel.git
cd NumIntel
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

## Configuration

Configure your API credentials in `NumIntel.py`.

**Required – Numverify**

- Website: [https://numverify.com/](https://numverify.com/)
- Obtain your API Access Key.
- Add it to NUMVERIFY_API_KEY in NumIntel.py.

**Optional – Hiya**

- Website: [https://www.hiya.com/](https://www.hiya.com/)
- Obtain API credentials if you have access to its phone lookup API.
- Add your key to HIYA_API_KEY.

**Optional – Twilio**

- Website: [https://www.twilio.com/](https://www.twilio.com/)
- Obtain your Account SID and Auth Token.
- Add them to TWILIO_SID and TWILIO_AUTH_TOKEN.

Add your credentials:

```python
NUMVERIFY_API_KEY = "YOUR_NUMVERIFY_API_KEY"
HIYA_API_KEY = "YOUR_HIYA_API_KEY"
TWILIO_SID = "YOUR_TWILIO_ACCOUNT_SID"
TWILIO_AUTH_TOKEN = "YOUR_TWILIO_AUTH_TOKEN"
```
---

## Usage

Run NumIntel:

```bash
python NumIntel.py
```

Follow the on-screen instructions to perform single or bulk phone number lookups.

---

## Disclaimer

NumIntel is intended for educational purposes, OSINT research, and authorized security investigations.

Users are responsible for complying with applicable laws, privacy requirements, and third-party service terms.

---

## License

See the [LICENSE](LICENSE) file for details.
