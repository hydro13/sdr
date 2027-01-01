# beast-feeder

Shares the aircraft messages you receive with community networks such as [adsb.fi](https://adsb.fi) and [adsb.lol](https://www.adsb.lol), directly from Windows. Linux and macOS work too. It is one Python file without dependencies and does not need the rest of this repository.

It reads from any receiver program that offers Beast output: the dashboard in this repository, readsb or dump1090. The networks' own feed scripts are for Linux.

## Use

You need Python 3.9 or newer and a receiver program with Beast output on port 30005. The dashboard here has that by itself while it receives aircraft from the HackRF.

See what would be sent, without sending anything:

```
python beast_feeder.py --preview
```

Send it, to one or more networks:

```
python beast_feeder.py --to adsb.fi --to adsb.lol
```

Stop with Ctrl+C. The program reconnects by itself and writes a line with totals every five minutes. To check that it works, open the network's website from the same internet connection: adsb.fi says on its home page whether you are feeding.

Other options: `--from HOST:PORT` for a receiver program elsewhere, and `--to HOST:PORT` for a network that is not in the list and accepts Beast data.

## What you share

Sent over the connection:

- the Mode S messages exactly as the aircraft transmitted them, with the time counter and signal strength that your receiver program adds (the dashboard here leaves both empty);
- a random id per network, made on first use. It is stored in `%LOCALAPPDATA%\beast-feeder` on Windows and `~/.local/state/beast-feeder` elsewhere. Treat it like a password: a network may use it to recognise you.

Never sent: your name, your antenna position, or anything else your receiver program puts in its output, such as a GPS position. Only Mode S messages pass through.

But a network does learn:

- **your public IP address**, as with every internet connection;
- **roughly where you are**, because the aircraft you hear are all around you. Networks calculate this, and may show an approximate location on their website.

The connection is not encrypted; the networks offer no encrypted one.

Read their terms first: [adsb.fi privacy policy](https://adsb.fi/privacy) and [adsb.lol privacy and license](https://www.adsb.lol/docs/privacy-license). By sending data to adsb.lol you waive your rights to that data (CC0).

## Not included

Multilateration (MLAT), which locates aircraft that do not transmit a position. It needs your exact antenna position and very precise timing. Use the networks' own Linux software for that.

## Tests

```
python -m pytest
```
