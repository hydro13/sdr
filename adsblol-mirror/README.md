# adsblol-mirror

Keeps an own copy of the [adsb.lol](https://www.adsb.lol) archive: the positions of all aircraft in the world that its receivers heard, one folder per day, in the original files. Stands alone and needs only Python 3.9 or newer (`convert_parquet.py` needs more, see below).

```
python mirror_adsblol.py E:/adsblol 2026-01-01
```

- About 3.5 GB per day in 2026, so about 1.3 TB for the whole year. The archive starts in February 2023; the first months have other file names and are not supported yet.
- Everything from the given day until yesterday; a second date ends it earlier. Newest day first, one file at a time. `--max-mbit 200` keeps the connection usable for others.
- Every file is checked against the SHA-256 that GitHub gives. Run the same command again after an interruption: it goes on where it was.
- `--check` reads the complete days back from the disk and removes files that got damaged there; the next run downloads those again.
- A day is complete when its folder has a file `SHA256SUMS`. The program stops when less than 20 GB would be left free.

To have Windows do this all the time, and get every new day within hours after it appears: `powershell -ExecutionPolicy Bypass -File windows\install-mirror.ps1 -Target E:/adsblol -First 2026-01-01` (with `-Remove` to stop).

Result: `E:/adsblol/2026/2026-12-30/v2026.12.30-planes-readsb-prod-0.tar.aa`, `.ab`, and so on. The pieces of a day are one tar archive; `README.txt` on the disk says how to unpack it.

`claude-sdr-control/import_adsblol.py --copy E:/adsblol` uses the copy for the airport routes.

## Search it

The original files hold one aircraft after the other, so every question means reading a whole day. `convert_parquet.py` turns the days into [Parquet](https://parquet.apache.org) files next to them, which answer most questions within a second:

```
pip install -r requirements.txt
python convert_parquet.py E:/adsblol
```

- `parquet/positions/2026-12-30.parquet`: every position (about 95 million per day), sorted by aircraft and time.
- `parquet/aircraft/2026-12-30.parquet`: registration, type and owner of the aircraft seen that day.

`find_flights.py E:/adsblol` then makes `parquet/flights/2026-12-30.parquet`: one row per flight that started that day, with callsign, departure and arrival airport, times and highest altitude, also across midnight. An airport is null when nobody received the aircraft there. `departure_ground` and `arrival_ground` are true when it was seen on the ground; otherwise it was low near that airport. `longest_gap` is the longest time in seconds without positions. It works out a day in about 20 seconds, once the days before and after it are there.

About 0.8 GB and 7 minutes per day with 4 processes. Days that are done are skipped. `install-mirror.ps1 -Parquet` does all this for every new day too. The columns are described at the top of `convert_parquet.py`.

Nothing has to run to use them. With [DuckDB](https://duckdb.org), from any language:

```sql
SELECT time, lat, lon, altitude, callsign
FROM 'E:/adsblol/parquet/positions/2026-12-*.parquet'
WHERE icao = '440409' ORDER BY time;
```

Searching by `icao` is fast because of the order; by callsign or area, a whole day is read, which takes some seconds. Altitudes are for standard pressure. Flights that pass midnight (UTC) continue in the file of the next day, and there are gaps where no receiver is, such as over oceans.

## License of the data

[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/). You may keep and use it. Name adsb.lol when you publish something made with it, and share a changed version of the data under the same license.
