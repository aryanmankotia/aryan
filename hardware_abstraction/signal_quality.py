"""
Signal Quality Monitoring for AXION Gen-2
Real-time assessment of EEG signal quality across all hardware types.

Quality metrics:
- Signal-to-noise ratio (SNR)
- Saturation detection
- Impedance-based quality
- Power spectral density analysis
- Artifact detection
- Overall quality score (0-100)
"""

import numpy as np
from scipy import signal as scipy_signal
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from collections import deque
import logging

logger = logging.getLogger(__name__)


@dataclass
class QualityMetrics:
    """Comprehensive signal quality metrics"""
    overall_score: float  # 0-100
    snr: float  # Signal-to-noise ratio (dB)
    impedance_score: float  # Based on electrode impedances
    saturation_score: float  # 0=saturated, 100=clean
    artifact_score: float  # 0=heavy artifacts, 100=clean
    frequency_quality: float  # Power distribution quality
    channel_scores: np.ndarray  # Per-channel quality (0-100)

    # Detailed diagnostics
    saturated_channels: List[int]
    high_impedance_channels: List[int]
    noisy_channels: List[int]
    recommendations: List[str]

    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'overall_score': self.overall_score,
            'snr': self.snr,
            'impedance_score': self.impedance_score,
            'saturation_score': self.saturation_score,
            'artifact_score': self.artifact_score,
            'frequency_quality': self.frequency_quality,
            'channel_scores': self.channel_scores.tolist(),
            'saturated_channels': self.saturated_channels,
            'high_impedance_channels': self.high_impedance_channels,
            'noisy_channels': self.noisy_channels,
            'recommendations': self.recommendations,
        }


class SignalQualityMonitor:
    """
    Real-time signal quality assessment.

    Uses sliding window analysis to continuously monitor signal quality
    and provide actionable feedback for clinical sessions.
    """

    def __init__(
        self,
        sampling_rate: int,
        num_channels: int,
        window_seconds: float = 2.0,
        impedance_threshold_kohm: float = 50.0,
        saturation_threshold: float = 0.95,
    ):
        """
        Initialize quality monitor.

        Args:
            sampling_rate: EEG sampling rate (Hz)
            num_channels: Number of EEG channels
            window_seconds: Analysis window duration
            impedance_threshold_kohm: Maximum acceptable impedance
            saturation_threshold: Fraction of range for saturation detection
        """
        self.sampling_rate = sampling_rate
        self.num_channels = num_channels
        self.window_samples = int(sampling_rate * window_seconds)
        self.impedance_threshold = impedance_threshold_kohm
        self.saturation_threshold = saturation_threshold

        # Sliding window buffer
        self.data_buffer = deque(maxlen=self.window_samples)

        # Quality history for trending
        self.quality_history = deque(maxlen=100)

        # EEG frequency bands (Hz)
        self.freq_bands = {
            'delta': (0.5, 4),
            'theta': (4, 8),
            'alpha': (8, 13),
            'beta': (13, 30),
            'gamma': (30, 50),
        }

    def update(self, data: np.ndarray, impedances: Optional[np.ndarray] = None) -> QualityMetrics:
        """
        Update quality assessment with new data.

        Args:
            data: EEG data sample (shape: [n_channels])
            impedances: Current impedances in kΩ (optional)

        Returns:
            Updated quality metrics
        """
        # Add to buffer
        self.data_buffer.append(data)

        # Need enough data for analysis
        if len(self.data_buffer) < self.window_samples // 2:
            # Return default metrics
            return self._default_metrics()

        # Convert buffer to array
        data_array = np.array(self.data_buffer)  # Shape: [n_samples, n_channels]

        # Calculate individual metrics
        snr = self._calculate_snr(data_array)
        impedance_score = self._calculate_impedance_score(impedances)
        saturation_score = self._calculate_saturation_score(data_array)
        artifact_score = self._calculate_artifact_score(data_array)
        frequency_quality = self._calculate_frequency_quality(data_array)
        channel_scores = self._calculate_channel_scores(data_array, impedances)

        # Overall score (weighted average)
        overall_score = (
            0.25 * (snr / 20.0 * 100) +  # SNR contribution
            0.25 * impedance_score +
            0.20 * saturation_score +
            0.15 * artifact_score +
            0.15 * frequency_quality
        )
        overall_score = np.clip(overall_score, 0, 100)

        # Identify problematic channels
        saturated_channels = self._find_saturated_channels(data_array)
        high_impedance_channels = self._find_high_impedance_channels(impedances)
        noisy_channels = self._find_noisy_channels(data_array)

        # Generate recommendations
        recommendations = self._generate_recommendations(
            overall_score,
            saturated_channels,
            high_impedance_channels,
            noisy_channels,
            impedances,
        )

        metrics = QualityMetrics(
            overall_score=overall_score,
            snr=snr,
            impedance_score=impedance_score,
            saturation_score=saturation_score,
            artifact_score=artifact_score,
            frequency_quality=frequency_quality,
            channel_scores=channel_scores,
            saturated_channels=saturated_channels,
            high_impedance_channels=high_impedance_channels,
            noisy_channels=noisy_channels,
            recommendations=recommendations,
        )

        # Add to history
        self.quality_history.append(overall_score)

        return metrics

    def _calculate_snr(self, data: np.ndarray) -> float:
        """
        Calculate signal-to-noise ratio.

        Args:
            data: EEG data [n_samples, n_channels]

        Returns:
            SNR in dB
        """
        # Signal power (using alpha band as signal of interest)
        freqs, psd = scipy_signal.welch(
            data,
            fs=self.sampling_rate,
            nperseg=min(256, len(data)),
            axis=0
        )

        # Alpha band power (8-13 Hz)
        alpha_idx = np.where((freqs >= 8) & (freqs <= 13))[0]
        signal_power = np.mean(psd[alpha_idx, :])

        # Noise power (>50 Hz, excluding physiological signals)
        noise_idx = np.where(freqs > 50)[0]
        if len(noise_idx) > 0:
            noise_power = np.mean(psd[noise_idx, :])
        else:
            noise_power = np.mean(psd) * 0.1  # Estimate

        # Calculate SNR
        snr_db = 10 * np.log10(signal_power / (noise_power + 1e-12))
        return float(np.clip(snr_db, 0, 40))

    def _calculate_impedance_score(self, impedances: Optional[np.ndarray]) -> float:
        """
        Score based on electrode impedances.

        Args:
            impedances: Impedance values in kΩ

        Returns:
            Score 0-100 (100 = all impedances good)
        """
        if impedances is None or np.any(np.isnan(impedances)):
            return 50.0  # Neutral score if no data

        # Score each channel: 100 if <5kΩ, 0 if >threshold
        scores = 100 * (1 - np.clip(impedances / self.impedance_threshold, 0, 1))
        return float(np.mean(scores))

    def _calculate_saturation_score(self, data: np.ndarray) -> float:
        """
        Detect signal saturation.

        Args:
            data: EEG data

        Returns:
            Score 0-100 (100 = no saturation)
        """
        # Estimate signal range (assuming ±200 mV typical)
        signal_range = 200.0
        saturation_level = signal_range * self.saturation_threshold

        # Count samples near saturation
        saturated_samples = np.sum(np.abs(data) > saturation_level)
        total_samples = data.size

        saturation_ratio = saturated_samples / total_samples
        score = 100 * (1 - saturation_ratio)

        return float(score)

    def _calculate_artifact_score(self, data: np.ndarray) -> float:
        """
        Detect artifacts (eye blinks, muscle activity, movement).

        Args:
            data: EEG data

        Returns:
            Score 0-100 (100 = no artifacts)
        """
        # Use variance and high-frequency content as artifact indicators
        variance = np.var(data, axis=0)
        mean_variance = np.mean(variance)

        # High variance suggests artifacts
        # Typical EEG variance ~100-1000 μV²
        artifact_threshold = 5000.0  # μV²
        variance_score = 100 * (1 - np.clip(mean_variance / artifact_threshold, 0, 1))

        # High-frequency content (muscle artifacts)
        freqs, psd = scipy_signal.welch(data, fs=self.sampling_rate, nperseg=min(256, len(data)), axis=0)
        hf_idx = np.where(freqs > 50)[0]
        if len(hf_idx) > 0:
            hf_power = np.mean(psd[hf_idx, :])
            total_power = np.mean(psd)
            hf_ratio = hf_power / (total_power + 1e-12)
            hf_score = 100 * (1 - np.clip(hf_ratio * 10, 0, 1))
        else:
            hf_score = 100.0

        # Combined score
        score = (variance_score + hf_score) / 2
        return float(score)

    def _calculate_frequency_quality(self, data: np.ndarray) -> float:
        """
        Assess frequency content quality.

        Args:
            data: EEG data

        Returns:
            Score 0-100
        """
        # Calculate power spectral density
        freqs, psd = scipy_signal.welch(data, fs=self.sampling_rate, nperseg=min(256, len(data)), axis=0)

        # Expected physiological bands should dominate
        band_powers = {}
        for band_name, (f_low, f_high) in self.freq_bands.items():
            band_idx = np.where((freqs >= f_low) & (freqs <= f_high))[0]
            if len(band_idx) > 0:
                band_powers[band_name] = np.mean(psd[band_idx, :])
            else:
                band_powers[band_name] = 0

        # Alpha and theta should be prominent in resting EEG
        physiological_power = band_powers['alpha'] + band_powers['theta']
        total_power = np.mean(psd)

        # Score based on physiological content
        physio_ratio = physiological_power / (total_power + 1e-12)
        score = 100 * np.clip(physio_ratio * 5, 0, 1)  # Scale factor 5

        return float(score)

    def _calculate_channel_scores(
        self,
        data: np.ndarray,
        impedances: Optional[np.ndarray]
    ) -> np.ndarray:
        """
        Calculate quality score for each channel.

        Returns:
            Array of scores (0-100) for each channel
        """
        scores = np.zeros(self.num_channels)

        for ch in range(self.num_channels):
            ch_data = data[:, ch]

            # Variance score
            variance = np.var(ch_data)
            var_score = 100 * (1 - np.clip(variance / 5000.0, 0, 1))

            # Saturation score
            saturated = np.sum(np.abs(ch_data) > 190) / len(ch_data)
            sat_score = 100 * (1 - saturated)

            # Impedance score
            if impedances is not None and not np.isnan(impedances[ch]):
                imp_score = 100 * (1 - np.clip(impedances[ch] / self.impedance_threshold, 0, 1))
            else:
                imp_score = 50.0

            # Combined
            scores[ch] = (var_score + sat_score + imp_score) / 3

        return scores

    def _find_saturated_channels(self, data: np.ndarray) -> List[int]:
        """Find channels with saturation"""
        saturated = []
        for ch in range(self.num_channels):
            if np.any(np.abs(data[:, ch]) > 190):  # Near ±200 mV limit
                saturated.append(ch)
        return saturated

    def _find_high_impedance_channels(self, impedances: Optional[np.ndarray]) -> List[int]:
        """Find channels with high impedance"""
        if impedances is None:
            return []
        return [int(ch) for ch in np.where(impedances > self.impedance_threshold)[0]]

    def _find_noisy_channels(self, data: np.ndarray) -> List[int]:
        """Find noisy channels"""
        noisy = []
        variances = np.var(data, axis=0)
        threshold = np.median(variances) * 3  # 3x median variance
        for ch in range(self.num_channels):
            if variances[ch] > threshold:
                noisy.append(ch)
        return noisy

    def _generate_recommendations(
        self,
        overall_score: float,
        saturated: List[int],
        high_impedance: List[int],
        noisy: List[int],
        impedances: Optional[np.ndarray],
    ) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []

        if overall_score < 50:
            recommendations.append("Overall signal quality is poor. Consider checking all electrodes.")

        if saturated:
            recommendations.append(
                f"Channels {saturated} are saturated. Reduce gain or check electrode placement."
            )

        if high_impedance:
            recommendations.append(
                f"Channels {high_impedance} have high impedance (>{self.impedance_threshold}kΩ). "
                f"Clean electrodes and reapply gel."
            )

        if noisy:
            recommendations.append(
                f"Channels {noisy} are very noisy. Check for loose connections or muscle artifacts."
            )

        if impedances is not None:
            avg_impedance = np.nanmean(impedances)
            if avg_impedance > 30:
                recommendations.append(
                    f"Average impedance is {avg_impedance:.1f}kΩ. Aim for <10kΩ for best results."
                )

        if len(recommendations) == 0:
            if overall_score > 80:
                recommendations.append("Excellent signal quality! Ready for session.")
            else:
                recommendations.append("Signal quality is acceptable.")

        return recommendations

    def _default_metrics(self) -> QualityMetrics:
        """Return default metrics when not enough data"""
        return QualityMetrics(
            overall_score=0.0,
            snr=0.0,
            impedance_score=0.0,
            saturation_score=0.0,
            artifact_score=0.0,
            frequency_quality=0.0,
            channel_scores=np.zeros(self.num_channels),
            saturated_channels=[],
            high_impedance_channels=[],
            noisy_channels=[],
            recommendations=["Collecting initial data..."],
        )

    def get_quality_trend(self) -> Dict[str, float]:
        """
        Get quality score trend over recent history.

        Returns:
            Statistics on quality trend
        """
        if len(self.quality_history) < 10:
            return {'trend': 'insufficient_data'}

        history_array = np.array(self.quality_history)

        return {
            'current': history_array[-1],
            'mean': float(np.mean(history_array)),
            'std': float(np.std(history_array)),
            'min': float(np.min(history_array)),
            'max': float(np.max(history_array)),
            'trend': 'improving' if history_array[-1] > np.mean(history_array[-10:]) else 'declining',
        }
