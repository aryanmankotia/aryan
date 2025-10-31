"""
ADS1298 Hardware Interface for AXION Gen-2
Implementation for Texas Instruments ADS1298 8-channel EEG-optimized AFE.

The ADS1298 is similar to ADS1299 but optimized for EEG:
- 8 channels, 24-bit resolution
- Up to 32 kSPS sampling rate (higher than ADS1299)
- Programmable gain (1x to 12x, slightly different from ADS1299)
- Built-in respiration impedance measurement
- Right Leg Drive (RLD) amplifier
- Lower cost than ADS1299 (~$30 vs ~$45)

Best for: Research-grade EEG, lower-cost prototypes
"""

import numpy as np
from typing import Optional
import logging

from hardware_abstraction.ads1299_interface import ADS1299Interface
from hardware_abstraction.base_interface import (
    BoardConfig,
    ChannelConfig,
    HardwareCapabilities,
    GainSetting,
    ReferenceMode,
)

logger = logging.getLogger(__name__)


class ADS1298Interface(ADS1299Interface):
    """
    ADS1298 8-channel EEG-optimized interface.

    Inherits most functionality from ADS1299 but with specific differences:
    - Different gain settings (max 12x instead of 24x)
    - Higher maximum sampling rate (32 kSPS)
    - Respiration impedance measurement support
    - Lower input impedance (100 MΩ vs 1 GΩ)
    """

    def __init__(self, port: str, baud_rate: int = 115200, config: Optional[BoardConfig] = None, callback: Optional = None):
        """Initialize ADS1298 interface"""
        super().__init__(port, baud_rate, config, callback)

        # ADS1298 specific gain values (max 12x)
        self.gain_values = {
            GainSetting.GAIN_1X: 1,
            GainSetting.GAIN_2X: 2,
            GainSetting.GAIN_4X: 4,
            GainSetting.GAIN_6X: 6,
            GainSetting.GAIN_8X: 8,
            GainSetting.GAIN_12X: 12,
        }

    def get_capabilities(self) -> HardwareCapabilities:
        """Get ADS1298 hardware capabilities"""
        return HardwareCapabilities(
            board_type="ADS1298",
            num_channels=8,
            max_sampling_rate=32000,  # 32 kSPS max (higher than ADS1299)
            bit_resolution=24,
            supports_impedance=True,
            supports_test_signal=True,
            supports_srb=True,
            supports_drl=True,
            min_gain=1,
            max_gain=12,  # Lower max gain than ADS1299
            available_gains=[1, 2, 4, 6, 8, 12],
            communication_protocol="serial",
            voltage_range=(-375.0, 375.0),  # mV at gain=12x (wider than ADS1299)
            input_impedance=100.0,  # 100 MΩ (lower than ADS1299)
            cmrr=105.0,  # 105 dB typical
            cost_estimate=145.0,  # ~$30 chip + components
        )

    def _get_default_config(self) -> BoardConfig:
        """Get default ADS1298 configuration"""
        channels = [
            ChannelConfig(
                channel_id=i,
                enabled=True,
                gain=GainSetting.GAIN_12X,  # Lower default gain
                reference_mode=ReferenceMode.AVERAGE_REFERENCE,
                bias_enable=True,
                srb_enable=True,
                label=f"CH{i+1}"
            )
            for i in range(8)
        ]

        return BoardConfig(
            board_type="ADS1298",
            sampling_rate=500,  # Higher default for research applications
            channels=channels,
        )

    async def check_respiration_impedance(self) -> float:
        """
        Measure respiration impedance (ADS1298-specific feature).

        Returns:
            Respiration impedance in kΩ
        """
        try:
            cmd = "RESP_IMPEDANCE\n"
            response = await self._send_command_with_response(cmd, timeout=2.0)
            if response:
                return float(response.decode().strip())
            return np.nan

        except Exception as e:
            logger.error(f"Respiration impedance check failed: {e}")
            return np.nan
