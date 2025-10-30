"""
Gain Settings and Calculations for ADS Series
Voltage range calculations and optimal gain selection.
"""

from typing import Tuple, Dict
from dataclasses import dataclass


@dataclass
class GainSettings:
    """
    Voltage ranges and gain calculations for ADS series.

    The ADS family uses Programmable Gain Amplifiers (PGA) to adjust
    the input range and resolution.
    """

    # Internal reference voltage for ADS series
    VREF_ADS1299 = 4.5  # Volts
    VREF_ADS1298 = 4.5  # Volts
    VREF_ADS1294 = 4.5  # Volts

    # Full-scale input voltage = ±VREF / Gain
    # Resolution = Full-scale / 2^23 (24-bit ADC)

    @staticmethod
    def get_voltage_range(board_type: str, gain: int) -> Tuple[float, float]:
        """
        Get voltage range in mV for given board and gain.

        Args:
            board_type: "ADS1299", "ADS1298", or "ADS1294"
            gain: Gain setting (1, 2, 4, 6, 8, 12, or 24)

        Returns:
            Tuple of (min_mv, max_mv)
        """
        vref = 4.5  # All ADS series use 4.5V reference

        # Full-scale voltage = ±VREF / Gain
        full_scale_v = vref / gain

        # Convert to mV
        return (-full_scale_v * 1000, full_scale_v * 1000)

    @staticmethod
    def get_resolution(gain: int) -> float:
        """
        Get voltage resolution in μV per bit.

        Args:
            gain: Gain setting

        Returns:
            Resolution in μV per LSB
        """
        vref = 4.5
        full_scale_v = vref / gain

        # 24-bit ADC: 2^23 = 8388608 steps (signed)
        resolution_v = full_scale_v / 8388608

        # Convert to μV
        return resolution_v * 1e6

    @staticmethod
    def recommend_gain(expected_signal_mv: float, board_type: str) -> int:
        """
        Recommend optimal gain for expected signal amplitude.

        Args:
            expected_signal_mv: Expected signal amplitude in mV (peak-to-peak)
            board_type: Board type

        Returns:
            Recommended gain setting
        """
        # Leave 20% headroom to prevent saturation
        headroom_factor = 1.2
        required_range = expected_signal_mv * headroom_factor

        # Available gains for each board
        if board_type == "ADS1298":
            available_gains = [1, 2, 4, 6, 8, 12]
        else:  # ADS1299, ADS1294
            available_gains = [1, 2, 4, 6, 8, 12, 24]

        # Find highest gain that can accommodate the signal
        for gain in reversed(available_gains):
            min_mv, max_mv = GainSettings.get_voltage_range(board_type, gain)
            voltage_range = max_mv - min_mv
            if voltage_range >= required_range:
                return gain

        # If signal too large, use lowest gain
        return available_gains[0]

    @staticmethod
    def get_all_ranges(board_type: str) -> Dict[int, Dict[str, float]]:
        """
        Get all voltage ranges and resolutions for a board.

        Args:
            board_type: Board type

        Returns:
            Dictionary mapping gain to range and resolution info
        """
        if board_type == "ADS1298":
            gains = [1, 2, 4, 6, 8, 12]
        else:
            gains = [1, 2, 4, 6, 8, 12, 24]

        ranges = {}
        for gain in gains:
            min_mv, max_mv = GainSettings.get_voltage_range(board_type, gain)
            resolution = GainSettings.get_resolution(gain)

            ranges[gain] = {
                'min_mv': min_mv,
                'max_mv': max_mv,
                'range_mv': max_mv - min_mv,
                'resolution_uv': resolution,
            }

        return ranges

    @staticmethod
    def calculate_voltage_from_adc(
        adc_value: int,
        gain: int,
        vref: float = 4.5
    ) -> float:
        """
        Convert ADC value to voltage in μV.

        Args:
            adc_value: 24-bit signed ADC value
            gain: Gain setting
            vref: Reference voltage (default: 4.5V)

        Returns:
            Voltage in μV
        """
        # ADC value is 24-bit signed: -2^23 to 2^23-1
        # Voltage = (ADC / 2^23) * (Vref / Gain)

        voltage_v = (adc_value / 8388608.0) * (vref / gain)
        return voltage_v * 1e6  # Convert to μV

    @staticmethod
    def print_gain_table(board_type: str) -> str:
        """
        Generate a formatted table of gain settings.

        Args:
            board_type: Board type

        Returns:
            Formatted table as string
        """
        ranges = GainSettings.get_all_ranges(board_type)

        lines = [
            f"\n{board_type} Gain Settings",
            "=" * 70,
            f"{'Gain':>6} | {'Range (mV)':>20} | {'Resolution (μV/bit)':>25}",
            "-" * 70,
        ]

        for gain in sorted(ranges.keys()):
            info = ranges[gain]
            range_str = f"±{info['max_mv']:.1f}"
            res_str = f"{info['resolution_uv']:.3f}"
            lines.append(f"{gain:>6}x | {range_str:>20} | {res_str:>25}")

        lines.append("=" * 70)

        # Add recommendations
        lines.append("\nRecommended Gains:")
        lines.append("  - EEG (typical 10-100 μV):     24x gain")
        lines.append("  - ECG (typical 1-2 mV):         6x gain")
        lines.append("  - EMG (typical 0.1-5 mV):      12x gain")
        lines.append("  - Large artifacts (>10 mV):     1-4x gain")

        return "\n".join(lines)


# Pre-calculated common scenarios
EEG_TYPICAL_GAIN = 24  # For ~100 μV signals
ECG_TYPICAL_GAIN = 6   # For ~1-2 mV signals
EMG_TYPICAL_GAIN = 12  # For ~1 mV signals
TESTING_GAIN = 24      # Maximum resolution for testing
