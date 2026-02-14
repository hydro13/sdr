# SubGHz App - TODO List

**App**: SubGHz (Sub-Gigahertz Communication)
**Status**: 🔴 Not Started (Planning Phase)
**Last Updated**: 2025-11-22

---

## 📡 What is SubGHz?

SubGHz refers to wireless communication below 1 GHz, commonly used for:
- IoT devices (sensors, smart home)
- Remote controls (garage doors, car keys)
- Wireless doorbells
- Weather stations
- Security systems
- LoRa/LoRaWAN devices

**Common Frequencies**:
- **315 MHz** - North America (car keys, garage doors)
- **433.92 MHz** - Europe, Asia (ISM band)
- **868 MHz** - Europe (LoRa, smart meters)
- **915 MHz** - North America (LoRa, ISM band)

**Protocols**:
- OOK (On-Off Keying)
- ASK (Amplitude Shift Keying)
- FSK (Frequency Shift Keying)
- LoRa (Long Range)
- Many proprietary protocols

---

## ✅ COMPLETED

**None yet** - This app is in planning phase.

---

## 🔥 HIGH PRIORITY (Phase 1: Basic SubGHz Reception)

### Core Functionality
- [ ] **Serial Console integration** - Control PortaPack SubGHz app
- [ ] **Protocol decoder** - Decode common SubGHz protocols
- [ ] **Signal capture** - Record raw SubGHz transmissions
- [ ] **Signal replay** - Replay captured signals (for testing)
- [ ] **Live monitoring** - Real-time SubGHz activity display

### Data Display
- [ ] **Captured signals list** - Table of recorded transmissions
- [ ] **Signal details** - Protocol, frequency, data, timestamp
- [ ] **Raw data display** - Hex/binary representation
- [ ] **Signal strength** - RSSI monitoring

---

## 🎨 MEDIUM PRIORITY (Phase 2: Protocol Support)

### Protocol Decoding
- [ ] **Princeton** - Common 433 MHz remote control protocol
- [ ] **RC Switch** - Arduino RC Switch library protocol
- [ ] **EV1527** - Learning code remote control
- [ ] **LoRa** - Long Range communication protocol
- [ ] **Custom protocols** - User-defined protocol decoder

### Analysis
- [ ] **Protocol identification** - Auto-detect protocol type
- [ ] **Bit pattern analysis** - Visualize bit patterns
- [ ] **Timing analysis** - Pulse width, gap analysis
- [ ] **Modulation detection** - OOK, ASK, FSK identification

---

## 🔧 LOW PRIORITY (Phase 3: Advanced Features)

### Signal Library
- [ ] **Signal database** - Save known signals
- [ ] **Signal naming** - Add descriptions to signals
- [ ] **Signal categories** - Organize by device type
- [ ] **Export/Import** - Share signal libraries

### Integration
- [ ] **Home automation** - Trigger signals from HA
- [ ] **MQTT publishing** - Publish captured signals
- [ ] **API control** - REST API for signal replay

---

## 💡 FUTURE IDEAS

- [ ] **Signal fuzzing** - Modify and test signal variations
- [ ] **Brute force** - Try all codes in range (for authorized testing)
- [ ] **Signal learning** - Learn new protocols automatically
- [ ] **Jamming detection** - Detect interference/jamming
- [ ] **LoRaWAN gateway** - Full LoRaWAN stack support

---

## ⚠️ CRITICAL WARNINGS

### 1. Replay Attack Legality
**WARNING**: Replaying captured signals may be ILLEGAL!
- **Car keys**: Illegal to replay (theft)
- **Garage doors**: Illegal if not your own
- **Security systems**: Illegal to interfere
- **Licensed frequencies**: Illegal without license

**Legal Use**:
- ✅ Your own devices for testing
- ✅ Authorized penetration testing
- ✅ Research in controlled environment
- ❌ Unauthorized access to property
- ❌ Vehicle theft
- ❌ Security system bypass

### 2. Frequency Regulations
Many SubGHz frequencies are regulated:
- ISM bands (433, 868, 915 MHz): License-free BUT power/duty cycle limited
- Other frequencies: May require license
- Check local regulations before transmitting

### 3. Interference
SubGHz devices are often critical:
- Medical devices (pacemakers)
- Industrial control systems
- Emergency systems
- Be careful not to cause interference

---

## 🐛 Known Issues

**None yet** - App not started.

---

## 🔗 Related Files

**Documentation**:
- [ROADMAP.md](ROADMAP.md) - SubGHz app mini-roadmap
- [SESSION-PROMPT.md](SESSION-PROMPT.md) - Claude Code start prompt
- [../../TODO.md](../../TODO.md) - Global TODO list

**External References**:
- [SubGHz Wikipedia](https://en.wikipedia.org/wiki/Sub-GHz)
- [PortaPack SubGHz Wiki](https://github.com/portapack-mayhem/mayhem-firmware/wiki)
- [Flipper Zero SubGHz](https://docs.flipper.net/sub-ghz) - Similar device for reference
- [LoRa Specification](https://lora-alliance.org/)

---

**Maintained by**: Robin (RetryR)
**Last Review**: 2025-11-22
**Next Review**: After Phase 1 implementation starts
