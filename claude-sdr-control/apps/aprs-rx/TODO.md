# APRS-RX

Positions, weather and messages that radio amateurs send, on a map. It receives the frequency of a region: 144.800 MHz in Europe, 144.390 MHz in North America, and others. The antenna needs about 50 cm. It only receives.

- Packets are found at several balances between the two tones, since transmitters differ. Made-up packets with increasing noise (`gen_packets -n 100` of Dire Wolf): 76 read, against 70 by Dire Wolf itself.
- Reads plain, compressed and Mic-E positions, objects, weather, status and messages. Telemetry is only counted.
- The list is kept in memory, and is empty after a restart.

## Ideas

- [ ] Keep the stations after a restart
- [ ] Distance and direction from the receiver
- [ ] Read packets with a single wrong bit

## Files

- `src/claude_sdr/decoders/aprs_decoder.py`: from samples to sound
- `src/claude_sdr/ax25.py`: packets from sound
- `src/claude_sdr/aprs.py`: what packets say, and the list of stations
- `static/aprs.html`, `aprs.js`: page
- `tests/test_aprs.py`: made-up packets through the whole chain
