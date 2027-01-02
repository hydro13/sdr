# Weather Station

Wireless thermometers and weather stations on 433.92 and 868.3 MHz. [rtl_433](https://github.com/merbanan/rtl_433) decodes them:

- macOS: `brew install rtl_433`
- Debian, Ubuntu: `apt install rtl-433`
- Windows: put `rtl_433.exe` of its releases in the PATH

## Ideas

- [ ] Keep the history after a restart
- [ ] Switch between both bands by itself
- [ ] Wireless M-Bus and other devices that rtl_433 knows

## Files

- `src/claude_sdr/decoders/rtl_433_decoder.py`: samples of the gateway to rtl_433, shared with SubGHz
- `src/claude_sdr/weather_sensors.py`: sensors heard, with a day of history
- `static/weather.html`, `weather.js`: page; shares `listen.js`, `listen.css` and `waterfall.js` with Airband and FM radio
- `tests/test_weather.py`: made-up thermometers through the whole chain
