"""
ADS1299 Hardware Interface for AXION Gen-2
Implementation for Texas Instruments ADS1299 8-channel, 24-bit EEG AFE.

The ADS1299 is a medical-grade analog front-end with:
- 8 channels, 24-bit resolution
- Up to 16 kSPS sampling rate
- Programmable gain (1x to 24x)
- Built-in test signal generation
- Lead-off detection (impedance measurement)
- DRL (Driven Right Leg) circuit
- SRB (Stimulus Response Buffer)

Communication: SPI via microcontroller (Arduino/STM32/ESP32)
Protocol: Custom serial protocol over UART/USB
"""

import asyncio
import serial
import struct
import numpy as np
from typing import Optional, List, Dict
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
from config.ads_registers import ADS1299Registers

logger = logging.getLogger(__name__)


class ADS1299Interface(BaseHardwareInterface):
    """
    ADS1299 8-channel medical-grade EEG interface.

    This implementation communicates with a microcontroller (Arduino/STM32/ESP32)
    that handles the SPI communication with the ADS1299 chip.

    Protocol Format (UART):
    - Commands: ASCII strings terminated with \n
    - Data: Binary packets with header and checksum
    - Baud rate: 115200 (configurable up to 921600)

    Performance Targets:
    - Sampling rate: 250-1000 Hz
    - Latency: <10ms
    - Impedance check: <8 seconds for all channels
    """

    # Protocol constants
    PACKET_START_BYTE = 0xA5
    PACKET_END_BYTE = 0x5A
    PACKET_SIZE = 27  # 1 (start) + 1 (seq) + 24 (data: 8ch × 3 bytes) + 1 (checksum) + 1 (end)

    # Command set
    CMD_RESET = "RESET\n"
    CMD_START = "START\n"
    CMD_STOP = "STOP\n"
    CMD_RDATAC = "RDATAC\n"  # Read data continuous
    CMD_SDATAC = "SDATAC\n"  # Stop data continuous
    CMD_CONFIG = "CONFIG {}\n"
    CMD_IMPEDANCE = "IMPEDANCE {}\n"
    CMD_TEST_SIGNAL = "TESTSIG {}\n"
    CMD_GAIN = "GAIN {} {}\n"
    CMD_REFERENCE = "REF {}\n"
    CMD_STATUS = "STATUS\n"

    def __init__(
        self,
        port: str,
        baud_rate: int = 115200,
        config: Optional[BoardConfig] = None,
        callback: Optional = None
    ):
        """
        Initialize ADS1299 interface.

        Args:
            port: Serial port (e.g., "/dev/ttyUSB0", "COM3")
            baud_rate: Communication speed (default: 115200)
            config: Board configuration
            callback: Data callback function
        """
        super().__init__(port, config, callback)
        self.baud_rate = baud_rate
        self.serial_connection: Optional[serial.Serial] = None
        self.read_task: Optional[asyncio.Task] = None

        # ADS1299 specific state
        self.adc_vref = 4.5  # Internal reference voltage (V)
        self.gain_values = {
            GainSetting.GAIN_1X: 1,
            GainSetting.GAIN_2X: 2,
            GainSetting.GAIN_4X: 4,
            GainSetting.GAIN_6X: 6,
            GainSetting.GAIN_8X: 8,
            GainSetting.GAIN_12X: 12,
            GainSetting.GAIN_24X: 24,
        }

        # Data buffer
        self.receive_buffer = bytearray()

    def get_capabilities(self) -> HardwareCapabilities:
        """Get ADS1299 hardware capabilities"""
        return HardwareCapabilities(
            board_type="ADS1299",
            num_channels=8,
            max_sampling_rate=16000,  # 16 kSPS max
            bit_resolution=24,
            supports_impedance=True,
            supports_test_signal=True,
            supports_srb=True,
            supports_drl=True,
            min_gain=1,
            max_gain=24,
            available_gains=[1, 2, 4, 6, 8, 12, 24],
            communication_protocol="serial",
            voltage_range=(-187.5, 187.5),  # mV at gain=24x
            input_impedance=1000.0,  # 1 GΩ
            cmrr=110.0,  # 110 dB typical
            cost_estimate=182.0,  # Component cost
        )

    def _get_default_config(self) -> BoardConfig:
        """Get default ADS1299 configuration"""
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
            for i in range(8)
        ]

        return BoardConfig(
            board_type="ADS1299",
            sampling_rate=250,  # Default to 250 Hz for clinical EEG
            channels=channels,
            test_signal_mode=TestSignalMode.OFF,
            drl_enable=True,
            srb_power_down=False,
            bias_voltage=0.0,
            target_latency_ms=10.0,
            impedance_check_interval=300,
            max_impedance_kohm=50.0,
            saturation_threshold=0.95,
        )

    async def connect(self) -> bool:
        """
        Connect to ADS1299 via microcontroller.

        Returns:
            True if connection successful

        Raises:
            ConnectionError: If hardware not found
        """
        try:
            self.status = ConnectionStatus.CONNECTING
            logger.info(f"Connecting to ADS1299 on {self.port} at {self.baud_rate} baud")

            # Open serial connection
            self.serial_connection = serial.Serial(
                port=self.port,
                baudrate=self.baud_rate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=1.0,
                write_timeout=1.0,
            )

            # Wait for microcontroller to boot
            await asyncio.sleep(0.5)

            # Flush any pending data
            self.serial_connection.reset_input_buffer()
            self.serial_connection.reset_output_buffer()

            # Send reset command
            await self.reset_board()

            # Verify communication
            status = await self._send_command_with_response(self.CMD_STATUS)
            if not status or b"ADS1299" not in status:
                raise ConnectionError("ADS1299 not responding or wrong board type")

            self.status = ConnectionStatus.CONNECTED
            self.connection_time = datetime.now()
            logger.info("ADS1299 connected successfully")

            # Apply default configuration
            await self.configure_board(self.config)

            return True

        except Exception as e:
            self.status = ConnectionStatus.ERROR
            self.last_error = str(e)
            logger.error(f"Failed to connect to ADS1299: {e}")
            if self.serial_connection and self.serial_connection.is_open:
                self.serial_connection.close()
            raise ConnectionError(f"ADS1299 connection failed: {e}")

    async def disconnect(self) -> None:
        """Disconnect from ADS1299"""
        try:
            # Stop streaming if active
            if self.is_streaming:
                await self.stop_streaming()

            # Cancel read task
            if self.read_task and not self.read_task.done():
                self.read_task.cancel()
                try:
                    await self.read_task
                except asyncio.CancelledError:
                    pass

            # Close serial connection
            if self.serial_connection and self.serial_connection.is_open:
                self.serial_connection.close()

            self.status = ConnectionStatus.DISCONNECTED
            logger.info("ADS1299 disconnected")

        except Exception as e:
            logger.error(f"Error during disconnect: {e}")
            self.last_error = str(e)

    async def start_streaming(self) -> bool:
        """Start continuous EEG data acquisition"""
        if self.status != ConnectionStatus.CONNECTED:
            raise RuntimeError("Not connected to hardware")

        if self.is_streaming:
            logger.warning("Already streaming")
            return True

        try:
            # Send start streaming command
            await self._send_command(self.CMD_RDATAC)
            await asyncio.sleep(0.1)
            await self._send_command(self.CMD_START)

            # Start async read task
            self.read_task = asyncio.create_task(self._read_data_loop())

            self.is_streaming = True
            self.status = ConnectionStatus.STREAMING
            self.sample_count = 0
            self.dropped_samples = 0
            logger.info("Started streaming EEG data")

            return True

        except Exception as e:
            logger.error(f"Failed to start streaming: {e}")
            self.last_error = str(e)
            return False

    async def stop_streaming(self) -> None:
        """Stop EEG data acquisition"""
        if not self.is_streaming:
            return

        try:
            # Stop data collection
            await self._send_command(self.CMD_STOP)
            await asyncio.sleep(0.1)
            await self._send_command(self.CMD_SDATAC)

            # Cancel read task
            if self.read_task and not self.read_task.done():
                self.read_task.cancel()
                try:
                    await self.read_task
                except asyncio.CancelledError:
                    pass

            self.is_streaming = False
            self.status = ConnectionStatus.CONNECTED
            logger.info("Stopped streaming")

        except Exception as e:
            logger.error(f"Error stopping stream: {e}")
            self.last_error = str(e)

    async def configure_channel(self, channel_id: int, config: ChannelConfig) -> bool:
        """
        Configure ADS1299 channel.

        Args:
            channel_id: Channel number (0-7)
            config: Channel configuration

        Returns:
            True if successful
        """
        if not (0 <= channel_id < 8):
            logger.error(f"Invalid channel ID: {channel_id}")
            return False

        try:
            # Build configuration byte
            # CHnSET register format:
            # [7] PD: 0=power down, 1=normal operation
            # [6:4] GAIN: 000=1x, 001=2x, 010=4x, 011=6x, 100=8x, 101=12x, 110=24x
            # [3] Reserved
            # [2:0] MUX: input selection
            gain_map = {1: 0, 2: 1, 4: 2, 6: 3, 8: 4, 12: 5, 24: 6}
            gain_bits = gain_map.get(self.gain_values[config.gain], 6) << 4

            pd_bit = 0 if not config.enabled else 0x80
            mux_bits = 0x00  # Normal electrode input

            config_byte = pd_bit | gain_bits | mux_bits

            # Send configuration command
            cmd = f"CONFIG_CH {channel_id} {config_byte}\n"
            await self._send_command(cmd)

            logger.debug(f"Configured channel {channel_id}: gain={config.gain.value}x, enabled={config.enabled}")
            return True

        except Exception as e:
            logger.error(f"Failed to configure channel {channel_id}: {e}")
            return False

    async def check_impedance(self, channel_id: Optional[int] = None) -> np.ndarray:
        """
        Measure electrode impedances using lead-off detection.

        The ADS1299 measures impedance by injecting a small AC signal and
        measuring the resulting voltage.

        Args:
            channel_id: Specific channel or None for all

        Returns:
            Array of impedance values in kΩ
        """
        try:
            if channel_id is not None:
                # Check single channel
                cmd = self.CMD_IMPEDANCE.format(channel_id)
                response = await self._send_command_with_response(cmd)
                if response:
                    impedance = float(response.decode().strip())
                    result = np.zeros(8)
                    result[channel_id] = impedance
                    return result
            else:
                # Check all channels
                cmd = self.CMD_IMPEDANCE.format("ALL")
                response = await self._send_command_with_response(cmd, timeout=8.0)
                if response:
                    # Parse response: "CH0:5.2,CH1:4.8,..."
                    impedances = np.zeros(8)
                    parts = response.decode().strip().split(',')
                    for part in parts:
                        if ':' in part:
                            ch, imp = part.split(':')
                            ch_num = int(ch.replace('CH', ''))
                            impedances[ch_num] = float(imp)
                    return impedances

            return np.zeros(8)

        except Exception as e:
            logger.error(f"Impedance check failed: {e}")
            return np.full(8, np.nan)

    async def set_test_signal(self, mode: TestSignalMode) -> bool:
        """
        Configure internal test signal.

        ADS1299 can generate:
        - 1Hz square wave
        - DC signal
        - Sine wave (via external circuit)

        Args:
            mode: Test signal mode

        Returns:
            True if successful
        """
        try:
            mode_map = {
                TestSignalMode.OFF: 0,
                TestSignalMode.SQUARE_WAVE: 1,
                TestSignalMode.DC: 2,
            }

            cmd = self.CMD_TEST_SIGNAL.format(mode_map.get(mode, 0))
            await self._send_command(cmd)
            logger.info(f"Test signal set to {mode.value}")
            return True

        except Exception as e:
            logger.error(f"Failed to set test signal: {e}")
            return False

    async def set_gain(self, channel_id: int, gain: GainSetting) -> bool:
        """Set channel gain"""
        if not (0 <= channel_id < 8):
            return False

        try:
            gain_value = self.gain_values[gain]
            cmd = self.CMD_GAIN.format(channel_id, gain_value)
            await self._send_command(cmd)
            logger.debug(f"Set channel {channel_id} gain to {gain_value}x")
            return True

        except Exception as e:
            logger.error(f"Failed to set gain: {e}")
            return False

    async def set_reference_mode(self, mode: ReferenceMode) -> bool:
        """Configure reference mode"""
        try:
            mode_map = {
                ReferenceMode.SINGLE_ENDED: 0,
                ReferenceMode.DIFFERENTIAL: 1,
                ReferenceMode.AVERAGE_REFERENCE: 2,
                ReferenceMode.SRB1: 3,
                ReferenceMode.SRB2: 4,
            }

            cmd = self.CMD_REFERENCE.format(mode_map.get(mode, 2))
            await self._send_command(cmd)
            logger.info(f"Reference mode set to {mode.value}")
            return True

        except Exception as e:
            logger.error(f"Failed to set reference mode: {e}")
            return False

    async def reset_board(self) -> bool:
        """Reset ADS1299 to default state"""
        try:
            await self._send_command(self.CMD_RESET)
            await asyncio.sleep(0.5)  # Wait for reset
            logger.info("ADS1299 reset complete")
            return True

        except Exception as e:
            logger.error(f"Reset failed: {e}")
            return False

    # ============================================================================
    # PRIVATE METHODS
    # ============================================================================

    async def _send_command(self, command: str) -> None:
        """Send command to microcontroller"""
        if self.serial_connection and self.serial_connection.is_open:
            self.serial_connection.write(command.encode())
            await asyncio.sleep(0.05)  # Small delay for processing

    async def _send_command_with_response(self, command: str, timeout: float = 2.0) -> Optional[bytes]:
        """Send command and wait for response"""
        if not self.serial_connection or not self.serial_connection.is_open:
            return None

        try:
            # Clear buffer
            self.serial_connection.reset_input_buffer()

            # Send command
            self.serial_connection.write(command.encode())

            # Wait for response
            start_time = asyncio.get_event_loop().time()
            response = bytearray()

            while (asyncio.get_event_loop().time() - start_time) < timeout:
                if self.serial_connection.in_waiting > 0:
                    data = self.serial_connection.read(self.serial_connection.in_waiting)
                    response.extend(data)
                    if b'\n' in response:
                        return bytes(response)
                await asyncio.sleep(0.01)

            return bytes(response) if response else None

        except Exception as e:
            logger.error(f"Command response error: {e}")
            return None

    async def _read_data_loop(self) -> None:
        """Async loop for reading EEG data packets"""
        logger.info("Starting data read loop")

        while self.is_streaming:
            try:
                # Check for available data
                if self.serial_connection and self.serial_connection.in_waiting > 0:
                    data = self.serial_connection.read(self.serial_connection.in_waiting)
                    self.receive_buffer.extend(data)

                    # Process complete packets
                    await self._process_packets()

                await asyncio.sleep(0.001)  # Small delay to prevent busy-waiting

            except asyncio.CancelledError:
                logger.info("Data read loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in read loop: {e}")
                self.last_error = str(e)
                await asyncio.sleep(0.1)

    async def _process_packets(self) -> None:
        """Process received data packets"""
        while len(self.receive_buffer) >= self.PACKET_SIZE:
            # Look for start byte
            start_idx = self.receive_buffer.find(self.PACKET_START_BYTE)
            if start_idx == -1:
                # No start byte found, clear buffer
                self.receive_buffer.clear()
                break

            # Remove data before start byte
            if start_idx > 0:
                self.receive_buffer = self.receive_buffer[start_idx:]

            # Check if we have a complete packet
            if len(self.receive_buffer) < self.PACKET_SIZE:
                break

            # Extract packet
            packet = self.receive_buffer[:self.PACKET_SIZE]

            # Verify end byte
            if packet[-1] != self.PACKET_END_BYTE:
                logger.warning("Invalid packet: missing end byte")
                self.receive_buffer = self.receive_buffer[1:]
                self.dropped_samples += 1
                continue

            # Verify checksum
            checksum = packet[-2]
            calculated_checksum = sum(packet[1:-2]) & 0xFF
            if checksum != calculated_checksum:
                logger.warning("Invalid packet: checksum mismatch")
                self.receive_buffer = self.receive_buffer[1:]
                self.dropped_samples += 1
                continue

            # Parse packet
            sample = self._parse_packet(packet)
            if sample:
                # Call callback if provided
                if self.callback:
                    self.callback(sample)

                self.sample_count += 1

            # Remove processed packet
            self.receive_buffer = self.receive_buffer[self.PACKET_SIZE:]

    def _parse_packet(self, packet: bytes) -> Optional[EEGSample]:
        """
        Parse binary data packet into EEG sample.

        Packet format (27 bytes):
        [0] Start byte (0xA5)
        [1] Sequence number
        [2-24] Channel data: 8 channels × 3 bytes (24-bit signed)
        [25] Checksum
        [26] End byte (0x5A)
        """
        try:
            timestamp = datetime.now().timestamp()
            sequence = packet[1]

            # Parse 24-bit channel data
            channel_data = np.zeros(8, dtype=np.float32)
            for ch in range(8):
                offset = 2 + (ch * 3)
                # 24-bit signed integer to 32-bit
                value = struct.unpack('>i', b'\x00' + packet[offset:offset+3])[0]
                if value & 0x800000:  # Sign extension
                    value |= 0xFF000000

                # Convert to microvolts
                # V = (ADC_value / 2^23) * Vref / Gain
                gain = self.gain_values[self.config.channels[ch].gain]
                voltage_uv = (value / 8388608.0) * (self.adc_vref / gain) * 1e6
                channel_data[ch] = voltage_uv

            # Create sample
            sample = EEGSample(
                timestamp=timestamp,
                channel_data=channel_data,
                sample_number=self.sample_count,
                board_type="ADS1299",
                sampling_rate=self.config.sampling_rate,
            )

            return sample

        except Exception as e:
            logger.error(f"Failed to parse packet: {e}")
            return None
