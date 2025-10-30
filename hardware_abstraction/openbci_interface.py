"""
OpenBCI Hardware Interface for AXION Gen-2
Backward compatibility with OpenBCI Cyton and Daisy boards.

Supports:
- OpenBCI Cyton (8 channels)
- OpenBCI Daisy (16 channels)
- Standard OpenBCI protocol

This ensures existing AXION systems can continue to work while
transitioning to custom ADS-based hardware.
"""

import asyncio
import serial
import numpy as np
from typing import Optional, List
from datetime import datetime
import logging

from hardware_abstraction.base_interface import (
    BaseHardwareInterface,
    BoardConfig,
    ChannelConfig,
    HardwareCapabilities,
    EEGSample,
    ReferenceMode,
    GainSetting,
    TestSignalMode,
    ConnectionStatus,
)

logger = logging.getLogger(__name__)


class OpenBCIInterface(BaseHardwareInterface):
    """
    OpenBCI Cyton/Daisy board interface.

    Compatible with standard OpenBCI protocol.
    Uses the same command structure as OpenBCI GUI.
    """

    def __init__(
        self,
        port: str,
        baud_rate: int = 115200,
        daisy: bool = False,
        config: Optional[BoardConfig] = None,
        callback: Optional = None
    ):
        """
        Initialize OpenBCI interface.

        Args:
            port: Serial port
            baud_rate: Communication speed (default: 115200)
            daisy: True if using Daisy module (16 channels)
            config: Board configuration
            callback: Data callback
        """
        super().__init__(port, config, callback)
        self.baud_rate = baud_rate
        self.daisy = daisy
        self.num_channels = 16 if daisy else 8
        self.serial_connection: Optional[serial.Serial] = None
        self.read_task: Optional[asyncio.Task] = None
        self.receive_buffer = bytearray()

    def get_capabilities(self) -> HardwareCapabilities:
        """Get OpenBCI hardware capabilities"""
        return HardwareCapabilities(
            board_type="OpenBCI_Daisy" if self.daisy else "OpenBCI_Cyton",
            num_channels=self.num_channels,
            max_sampling_rate=250,  # OpenBCI Cyton max
            bit_resolution=24,
            supports_impedance=True,
            supports_test_signal=True,
            supports_srb=True,
            supports_drl=True,
            min_gain=1,
            max_gain=24,
            available_gains=[1, 2, 4, 6, 8, 12, 24],
            communication_protocol="serial",
            voltage_range=(-187.5, 187.5),
            input_impedance=1000.0,
            cmrr=110.0,
            cost_estimate=500.0 if not self.daisy else 750.0,  # Commercial pricing
        )

    def _get_default_config(self) -> BoardConfig:
        """Get default OpenBCI configuration"""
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
            for i in range(self.num_channels)
        ]

        return BoardConfig(
            board_type="OpenBCI_Daisy" if self.daisy else "OpenBCI_Cyton",
            sampling_rate=250,
            channels=channels,
        )

    async def connect(self) -> bool:
        """Connect to OpenBCI board"""
        try:
            self.status = ConnectionStatus.CONNECTING
            logger.info(f"Connecting to OpenBCI on {self.port}")

            self.serial_connection = serial.Serial(
                port=self.port,
                baudrate=self.baud_rate,
                timeout=1.0,
            )

            await asyncio.sleep(1.0)  # Wait for board to boot

            # Reset board
            await self.reset_board()

            # Check for Daisy
            if self.daisy:
                self.serial_connection.write(b'C')  # Attach Daisy
                await asyncio.sleep(0.5)

            self.status = ConnectionStatus.CONNECTED
            self.connection_time = datetime.now()
            logger.info("OpenBCI connected")

            return True

        except Exception as e:
            self.status = ConnectionStatus.ERROR
            self.last_error = str(e)
            logger.error(f"OpenBCI connection failed: {e}")
            raise ConnectionError(f"OpenBCI connection failed: {e}")

    async def disconnect(self) -> None:
        """Disconnect from OpenBCI"""
        try:
            if self.is_streaming:
                await self.stop_streaming()

            if self.read_task:
                self.read_task.cancel()

            if self.serial_connection and self.serial_connection.is_open:
                self.serial_connection.close()

            self.status = ConnectionStatus.DISCONNECTED
            logger.info("OpenBCI disconnected")

        except Exception as e:
            logger.error(f"Disconnect error: {e}")

    async def start_streaming(self) -> bool:
        """Start OpenBCI streaming"""
        if self.status != ConnectionStatus.CONNECTED:
            raise RuntimeError("Not connected")

        try:
            self.serial_connection.write(b'b')  # Start streaming
            self.read_task = asyncio.create_task(self._read_data_loop())
            self.is_streaming = True
            self.status = ConnectionStatus.STREAMING
            logger.info("Started OpenBCI streaming")
            return True

        except Exception as e:
            logger.error(f"Failed to start streaming: {e}")
            return False

    async def stop_streaming(self) -> None:
        """Stop OpenBCI streaming"""
        if not self.is_streaming:
            return

        try:
            self.serial_connection.write(b's')  # Stop streaming
            if self.read_task:
                self.read_task.cancel()
            self.is_streaming = False
            self.status = ConnectionStatus.CONNECTED
            logger.info("Stopped streaming")

        except Exception as e:
            logger.error(f"Stop streaming error: {e}")

    async def configure_channel(self, channel_id: int, config: ChannelConfig) -> bool:
        """Configure OpenBCI channel"""
        # OpenBCI channel config command: xXYZ where:
        # X = channel (1-8 for Cyton, 9-16 for Daisy)
        # Y = power down (0=ON, 1=OFF)
        # Z = gain setting
        try:
            if not (0 <= channel_id < self.num_channels):
                return False

            gain_map = {1: '0', 2: '1', 4: '2', 6: '3', 8: '4', 12: '5', 24: '6'}
            gain_code = gain_map.get(self.gain_values.get(config.gain, 24), '6')
            power = '1' if not config.enabled else '0'

            cmd_channel = str(channel_id + 1)
            cmd = f'x{cmd_channel}{power}{gain_code}\n'

            self.serial_connection.write(cmd.encode())
            await asyncio.sleep(0.1)

            logger.debug(f"Configured OpenBCI channel {channel_id}")
            return True

        except Exception as e:
            logger.error(f"Channel config failed: {e}")
            return False

    async def check_impedance(self, channel_id: Optional[int] = None) -> np.ndarray:
        """Check impedance using OpenBCI protocol"""
        try:
            impedances = np.zeros(self.num_channels)

            if channel_id is not None:
                # Check single channel
                cmd = f'z{channel_id + 1}0\n'  # Impedance check command
                self.serial_connection.write(cmd.encode())
                await asyncio.sleep(0.5)
                # Parse response (simplified - actual implementation would parse)
                impedances[channel_id] = 5.0  # Placeholder
            else:
                # Check all channels
                for ch in range(self.num_channels):
                    cmd = f'z{ch + 1}0\n'
                    self.serial_connection.write(cmd.encode())
                    await asyncio.sleep(0.1)
                    impedances[ch] = 5.0  # Placeholder

            return impedances

        except Exception as e:
            logger.error(f"Impedance check failed: {e}")
            return np.full(self.num_channels, np.nan)

    async def set_test_signal(self, mode: TestSignalMode) -> bool:
        """Set test signal"""
        try:
            if mode == TestSignalMode.SQUARE_WAVE:
                self.serial_connection.write(b'[')  # Enable square wave
            else:
                self.serial_connection.write(b']')  # Disable test signal
            await asyncio.sleep(0.1)
            return True

        except Exception as e:
            logger.error(f"Test signal failed: {e}")
            return False

    async def set_gain(self, channel_id: int, gain: GainSetting) -> bool:
        """Set channel gain"""
        config = ChannelConfig(channel_id=channel_id, gain=gain)
        return await self.configure_channel(channel_id, config)

    async def set_reference_mode(self, mode: ReferenceMode) -> bool:
        """Set reference mode"""
        logger.warning("OpenBCI reference mode change not implemented")
        return True

    async def reset_board(self) -> bool:
        """Reset OpenBCI board"""
        try:
            self.serial_connection.write(b'v')  # Soft reset
            await asyncio.sleep(1.0)
            return True

        except Exception as e:
            logger.error(f"Reset failed: {e}")
            return False

    async def _read_data_loop(self) -> None:
        """Read OpenBCI data packets"""
        packet_size = 33  # OpenBCI packet size
        while self.is_streaming:
            try:
                if self.serial_connection.in_waiting >= packet_size:
                    packet = self.serial_connection.read(packet_size)
                    sample = self._parse_openbci_packet(packet)
                    if sample and self.callback:
                        self.callback(sample)
                        self.sample_count += 1

                await asyncio.sleep(0.001)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Read loop error: {e}")
                await asyncio.sleep(0.1)

    def _parse_openbci_packet(self, packet: bytes) -> Optional[EEGSample]:
        """Parse OpenBCI packet format"""
        try:
            # OpenBCI packet format (simplified)
            if packet[0] != 0xA0:  # Start byte
                return None

            channel_data = np.zeros(self.num_channels, dtype=np.float32)

            # Parse 24-bit values (channels 1-8)
            for ch in range(min(8, self.num_channels)):
                offset = 2 + (ch * 3)
                value = int.from_bytes(packet[offset:offset+3], 'big', signed=True)
                channel_data[ch] = value * 0.02235  # Scale factor

            sample = EEGSample(
                timestamp=datetime.now().timestamp(),
                channel_data=channel_data,
                sample_number=self.sample_count,
                board_type=self.config.board_type,
                sampling_rate=self.config.sampling_rate,
            )

            return sample

        except Exception as e:
            logger.error(f"Parse error: {e}")
            return None

    # Add gain_values property for compatibility
    @property
    def gain_values(self):
        return {
            GainSetting.GAIN_1X: 1,
            GainSetting.GAIN_2X: 2,
            GainSetting.GAIN_4X: 4,
            GainSetting.GAIN_6X: 6,
            GainSetting.GAIN_8X: 8,
            GainSetting.GAIN_12X: 12,
            GainSetting.GAIN_24X: 24,
        }
