# FM Radio

FM radio (87.5-108 MHz) in the browser with RDS: station name, program type, radio text, traffic and alternative frequencies.

## Ideas

- [ ] Stereo sound
- [ ] De-emphasis of 75 µs and the American program types
- [ ] Artist and title as separate fields (RadioText+)
- [ ] Map of where a station is received

## Files

- `src/claude_sdr/decoders/fm_decoder.py`: sound and the scan for stations
- `src/claude_sdr/rds.py`: RDS
- `static/fm.html`, `fm.js`: page; shares `listen.js`, `listen.css` and `waterfall.js` with Airband
- `tests/test_fm_decoder.py`, `tests/test_fm_server.py`
