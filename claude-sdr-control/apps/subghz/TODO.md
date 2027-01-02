# SubGHz

A log of remotes, doorbells, alarm sensors and other short transmissions around 315, 433.92, 868.3 and 915 MHz. It only receives. Needs [rtl_433](https://github.com/merbanan/rtl_433), see `apps/weatherstation/TODO.md`.

- Every transmission is found by its strength above the noise at its own frequency, as in the waterfall. Lone short pulses of motors and power supplies are left out.
- rtl_433 tells which device it was. What it reads without a clear transmission at that moment is left out.
- Remotes with a fixed code of short and long pulses (EV1527 and the like) are read here, whatever their clock.
- Tyre pressure sensors are shown without their number, which would tell which cars pass by.

## Ideas

- [ ] Two transmissions at the same time on different frequencies become one
- [ ] Keep the log after a restart
- [ ] A message when a chosen device is heard, such as the doorbell
- [ ] Read more kinds of pulses, such as Manchester

## Files

- `src/claude_sdr/decoders/rtl_433_decoder.py`: samples of the gateway to rtl_433, shared with the weather station
- `src/claude_sdr/decoders/subghz_decoder.py`: matches transmissions and devices
- `src/claude_sdr/bursts.py`: finds and measures transmissions, reads simple remotes
- `src/claude_sdr/transmissions.py`: the log
- `static/subghz.html`, `subghz.js`: page
- `tests/test_subghz.py`: made-up remotes through the whole chain
