# NumIntel user guide

## Menu
| Option | Action |
|---|---|
| 1 | Look up one number |
| 2 | Bulk lookup from a `.txt` or `.csv` file |
| 3 | Save API keys and default country |
| 4 | Test API keys |
| 5 | Search or clear history |
| 0 | Exit |

## Number lists
One number per line, or a CSV with a phone column. Use `+` and the country code; other numbers use the default country (`IN`). Duplicates are removed.

## API keys (optional)
- **Numverify:** country, location, carrier, line type. Requests are sent over plain HTTP.
- **Twilio:** carrier and line type. This is paid per lookup.

Keys show as `*` while typed. Enter keeps a key; `-` deletes it.

## Command options
`-n`, `-f`, `--export csv,xlsx,html,pdf|all`, `--country`, `--carrier`, `--fresh`

## Where data is kept
| Data | Location |
|---|---|
| Keys | `~/.config/numintel/config.json` |
| Cache, history, unfinished runs | `~/.local/share/numintel/data.db` |
| Reports | `~/NumIntel_reports/` |

Files are readable only by your user but are **not encrypted**. Cache lasts 30 days. Type `clear` in History to delete history, cache and unfinished runs.

## Update or remove
```bash
pipx upgrade numintel     # if no change: pipx reinstall numintel
pipx uninstall numintel
```

## Troubleshooting
- **Command not found:** run `pipx ensurepath` and open a new terminal.
- **No file window:** install `zenity`, or type the path.
- **Typing is invisible:** type `reset` and press Enter.
- **HTTP 401:** check your Twilio SID and token.
