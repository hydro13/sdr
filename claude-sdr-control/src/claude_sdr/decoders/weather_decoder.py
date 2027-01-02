"""Weather Decoder - Wireless thermometers and weather stations on 433 and 868 MHz."""

from .rtl_433_decoder import Rtl433Decoder


class WeatherDecoder(Rtl433Decoder):
    """Receive one band of weather sensors; see weather_sensors.py for what they send."""

    name = "weather"
    BANDS = (433.92, 868.3)
