"""
ADS Series Register Definitions
Complete register maps for ADS1299, ADS1298, and ADS1294.

Based on Texas Instruments datasheets:
- ADS1299: SBAS499C
- ADS1298: SBAS513F
- ADS1294: SBAS504D
"""

from typing import Dict, Any
from dataclasses import dataclass


@dataclass
class ADS1299Registers:
    """
    ADS1299 Register Map
    8-channel, 24-bit EEG/ECG AFE
    """

    # Device settings (Read-only)
    ID = 0x00  # Device ID register

    # Global settings
    CONFIG1 = 0x01  # Configuration register 1
    CONFIG2 = 0x02  # Configuration register 2
    CONFIG3 = 0x03  # Configuration register 3
    LOFF = 0x04  # Lead-off control register

    # Channel-specific registers (1-8)
    CH1SET = 0x05  # Channel 1 settings
    CH2SET = 0x06  # Channel 2 settings
    CH3SET = 0x07  # Channel 3 settings
    CH4SET = 0x08  # Channel 4 settings
    CH5SET = 0x09  # Channel 5 settings
    CH6SET = 0x0A  # Channel 6 settings
    CH7SET = 0x0B  # Channel 7 settings
    CH8SET = 0x0C  # Channel 8 settings

    # Lead-off sensing
    LOFF_SENSP = 0x0F  # Lead-off positive signal
    LOFF_SENSN = 0x10  # Lead-off negative signal
    LOFF_FLIP = 0x11  # Lead-off flip
    LOFF_STATP = 0x12  # Lead-off status positive
    LOFF_STATN = 0x13  # Lead-off status negative

    # GPIO and other
    GPIO = 0x14  # General-purpose I/O register
    PACE = 0x15  # Pace detect register
    RESP = 0x16  # Respiration control
    CONFIG4 = 0x17  # Configuration register 4
    WCT1 = 0x18  # Wilson center terminal
    WCT2 = 0x19  # Wilson center terminal

    # Commands
    CMD_WAKEUP = 0x02  # Wake up from standby
    CMD_STANDBY = 0x04  # Enter standby
    CMD_RESET = 0x06  # Reset
    CMD_START = 0x08  # Start conversion
    CMD_STOP = 0x0A  # Stop conversion
    CMD_RDATAC = 0x10  # Read data continuous
    CMD_SDATAC = 0x11  # Stop read data continuous
    CMD_RDATA = 0x12  # Read data by command
    CMD_RREG = 0x20  # Read register (RREG + register address)
    CMD_WREG = 0x40  # Write register (WREG + register address)

    # CONFIG1 register bits
    @staticmethod
    def config1_sample_rate(rate: int) -> int:
        """
        Generate CONFIG1 value for sampling rate.

        Args:
            rate: Sampling rate in Hz (250, 500, 1000, 2000, 4000, 8000, 16000)

        Returns:
            CONFIG1 register value
        """
        rate_map = {
            16000: 0x00,
            8000: 0x01,
            4000: 0x02,
            2000: 0x03,
            1000: 0x04,
            500: 0x05,
            250: 0x06,
        }
        dr_bits = rate_map.get(rate, 0x06)  # Default to 250 Hz
        return 0x90 | dr_bits  # HR mode, CLK_EN = 0

    # CHnSET register bits
    @staticmethod
    def channel_config(
        power_down: bool = False,
        gain: int = 24,
        mux: int = 0,
    ) -> int:
        """
        Generate CHnSET register value.

        Args:
            power_down: True to power down channel
            gain: Gain setting (1, 2, 4, 6, 8, 12, 24)
            mux: Input multiplexer (0=normal, 1=shorted, 5=test signal)

        Returns:
            CHnSET register value
        """
        pd_bit = 0x00 if power_down else 0x80

        gain_map = {1: 0x00, 2: 0x10, 4: 0x20, 6: 0x30, 8: 0x40, 12: 0x50, 24: 0x60}
        gain_bits = gain_map.get(gain, 0x60)

        mux_bits = mux & 0x07

        return pd_bit | gain_bits | mux_bits

    # CONFIG2 register bits
    CONFIG2_DEFAULT = 0xC0  # Test signal internal, CLK connected

    # CONFIG3 register bits
    @staticmethod
    def config3_settings(
        ref_buf_enable: bool = True,
        bias_meas_enable: bool = False,
        biasref_int: bool = True,
        pd_bias: bool = False,
        bias_loff_sense: bool = False,
        bias_stat: bool = True,
    ) -> int:
        """Generate CONFIG3 register value."""
        value = 0xE0  # Reserved bits
        if ref_buf_enable:
            value |= 0x80
        if bias_meas_enable:
            value |= 0x10
        if biasref_int:
            value |= 0x08
        if not pd_bias:
            value |= 0x04
        if bias_loff_sense:
            value |= 0x02
        if bias_stat:
            value |= 0x01
        return value

    # Test signal settings
    MUX_NORMAL = 0x00  # Normal electrode input
    MUX_SHORTED = 0x01  # Input shorted
    MUX_BIAS_MEAS = 0x02  # Bias measurement
    MUX_MVDD = 0x03  # MVDD for supply testing
    MUX_TEMP = 0x04  # Temperature sensor
    MUX_TEST_SIGNAL = 0x05  # Test signal
    MUX_BIAS_DRP = 0x06  # Bias drive positive
    MUX_BIAS_DRN = 0x07  # Bias drive negative


@dataclass
class ADS1298Registers(ADS1299Registers):
    """
    ADS1298 Register Map
    Identical to ADS1299 but with different gain options (max 12x).
    """

    @staticmethod
    def channel_config(
        power_down: bool = False,
        gain: int = 12,  # Max gain is 12x for ADS1298
        mux: int = 0,
    ) -> int:
        """Generate CHnSET register value for ADS1298."""
        pd_bit = 0x00 if power_down else 0x80

        gain_map = {1: 0x00, 2: 0x10, 4: 0x20, 6: 0x30, 8: 0x40, 12: 0x50}
        gain_bits = gain_map.get(gain, 0x50)  # Default to 12x

        mux_bits = mux & 0x07

        return pd_bit | gain_bits | mux_bits


@dataclass
class ADS1294Registers(ADS1299Registers):
    """
    ADS1294 Register Map
    4-channel version, otherwise identical to ADS1299.
    """

    # Only 4 channel-specific registers
    CH1SET = 0x05
    CH2SET = 0x06
    CH3SET = 0x07
    CH4SET = 0x08

    # Adjusted addresses for lead-off sensing (4-channel)
    LOFF_SENSP = 0x0B
    LOFF_SENSN = 0x0C
    LOFF_FLIP = 0x0D
    LOFF_STATP = 0x0E
    LOFF_STATN = 0x0F

    GPIO = 0x11
    PACE = 0x12
    RESP = 0x13
    CONFIG4 = 0x14
    WCT1 = 0x15
    WCT2 = 0x16


# Utility functions
def get_register_name(board_type: str, address: int) -> str:
    """
    Get register name from address.

    Args:
        board_type: "ADS1299", "ADS1298", or "ADS1294"
        address: Register address

    Returns:
        Register name as string
    """
    reg_map = {
        "ADS1299": ADS1299Registers,
        "ADS1298": ADS1298Registers,
        "ADS1294": ADS1294Registers,
    }

    regs = reg_map.get(board_type, ADS1299Registers)

    for attr_name in dir(regs):
        attr_value = getattr(regs, attr_name)
        if isinstance(attr_value, int) and attr_value == address:
            return attr_name

    return f"UNKNOWN_0x{address:02X}"


def create_default_config(board_type: str, sampling_rate: int = 250) -> Dict[str, int]:
    """
    Create default register configuration.

    Args:
        board_type: Board type
        sampling_rate: Desired sampling rate

    Returns:
        Dictionary of register addresses to values
    """
    reg_class = ADS1299Registers
    if board_type == "ADS1298":
        reg_class = ADS1298Registers
    elif board_type == "ADS1294":
        reg_class = ADS1294Registers

    config = {
        reg_class.CONFIG1: reg_class.config1_sample_rate(sampling_rate),
        reg_class.CONFIG2: reg_class.CONFIG2_DEFAULT,
        reg_class.CONFIG3: reg_class.config3_settings(),
    }

    # Configure all channels
    num_channels = 4 if board_type == "ADS1294" else 8
    max_gain = 12 if board_type == "ADS1298" else 24

    for ch in range(num_channels):
        ch_reg = reg_class.CH1SET + ch
        config[ch_reg] = reg_class.channel_config(
            power_down=False,
            gain=max_gain,
            mux=reg_class.MUX_NORMAL
        )

    return config
