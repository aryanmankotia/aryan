"""
ADS1294 Hardware Interface for AXION Gen-2
Implementation for Texas Instruments ADS1294 4-channel compact AFE.

The ADS1294 is the compact version:
- 4 channels, 24-bit resolution
- Up to 32 kSPS sampling rate
- Same quality as ADS1299 but fewer channels
- Smaller form factor
- Lower cost (~$20 chip)

Best for: Compact prototypes, single-limb rehab, cost-sensitive applications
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


class ADS1294Interface(ADS1299Interface):
    """
    ADS1294 4-channel compact interface.

    Inherits most functionality from ADS1299 but with:
    - Only 4 channels instead of 8
    - Same medical-grade specs as ADS1299
    - Smaller PCB footprint
    - Lower cost
    """

    # 4-channel packet is smaller
    PACKET_SIZE = 15  # 1 (start) + 1 (seq) + 12 (data: 4ch × 3 bytes) + 1 (checksum) + 1 (end)

    def __init__(self, port: str, baud_rate: int = 115200, config: Optional[BoardConfig] = None, callback: Optional = None):
        """Initialize ADS1294 interface"""
        super().__init__(port, baud_rate, config, callback)

    def get_capabilities(self) -> HardwareCapabilities:
        """Get ADS1294 hardware capabilities"""
        return HardwareCapabilities(
            board_type="ADS1294",
            num_channels=4,  # Only 4 channels
            max_sampling_rate=32000,  # 32 kSPS max
            bit_resolution=24,
            supports_impedance=True,
            supports_test_signal=True,
            supports_srb=True,
            supports_drl=True,
            min_gain=1,
            max_gain=24,  # Same as ADS1299
            available_gains=[1, 2, 4, 6, 8, 12, 24],
            communication_protocol="serial",
            voltage_range=(-187.5, 187.5),  # mV at gain=24x
            input_impedance=1000.0,  # 1 GΩ
            cmrr=110.0,  # 110 dB typical
            cost_estimate=95.0,  # ~$20 chip + components (much cheaper)
        )

    def _get_default_config(self) -> BoardConfig:
        """Get default ADS1294 configuration"""
        channels = [
            ChannelConfig(
                channel_id=i,
                enabled=True,
                gain=GainSetting.GAIN_24X,
                reference_mode=ReferenceMode.AVERAGE_REFERENCE,
                bias_enable=True,
                srb_enable=True,
                label=f"CH{i+1}"
            )
            for i in range(4)  # Only 4 channels
        ]

        return BoardConfig(
            board_type="ADS1294",
            sampling_rate=250,
            channels=channels,
        )

    async def check_impedance(self, channel_id: Optional[int] = None) -> np.ndarray:
        """
        Measure electrode impedances.

        Returns:
            Array of 4 impedance values in kΩ
        """
        try:
            if channel_id is not None:
                # Check single channel (0-3)
                if not (0 <= channel_id < 4):
                    logger.error(f"Invalid channel ID for ADS1294: {channel_id}")
                    return np.zeros(4)

                cmd = self.CMD_IMPEDANCE.format(channel_id)
                response = await self._send_command_with_response(cmd)
                if response:
                    impedance = float(response.decode().strip())
                    result = np.zeros(4)
                    result[channel_id] = impedance
                    return result
            else:
                # Check all 4 channels
                cmd = self.CMD_IMPEDANCE.format("ALL")
                response = await self._send_command_with_response(cmd, timeout=5.0)
                if response:
                    impedances = np.zeros(4)
                    parts = response.decode().strip().split(',')
                    for part in parts:
                        if ':' in part:
                            ch, imp = part.split(':')
                            ch_num = int(ch.replace('CH', ''))
                            if ch_num < 4:
                                impedances[ch_num] = float(imp)
                    return impedances

            return np.zeros(4)

        except Exception as e:
            logger.error(f"Impedance check failed: {e}")
            return np.full(4, np.nan)

    def _parse_packet(self, packet: bytes) -> Optional:
        """
        Parse binary data packet for 4 channels.

        Packet format (15 bytes):
        [0] Start byte (0xA5)
        [1] Sequence number
        [2-13] Channel data: 4 channels × 3 bytes (24-bit signed)
        [14] Checksum
        [15] End byte (0x5A)
        """
        try:
            from datetime import datetime
            from hardware_abstraction.base_interface import EEGSample
            import struct

            timestamp = datetime.now().timestamp()
            sequence = packet[1]

            # Parse 24-bit channel data (only 4 channels)
            channel_data = np.zeros(4, dtype=np.float32)
            for ch in range(4):
                offset = 2 + (ch * 3)
                value = struct.unpack('>i', b'\x00' + packet[offset:offset+3])[0]
                if value & 0x800000:
                    value |= 0xFF000000

                gain = self.gain_values[self.config.channels[ch].gain]
                voltage_uv = (value / 8388608.0) * (self.adc_vref / gain) * 1e6
                channel_data[ch] = voltage_uv

            sample = EEGSample(
                timestamp=timestamp,
                channel_data=channel_data,
                sample_number=self.sample_count,
                board_type="ADS1294",
                sampling_rate=self.config.sampling_rate,
            )

            return sample

        except Exception as e:
            logger.error(f"Failed to parse packet: {e}")
            return None
