"""
Universal EEG Signal Processor for AXION Gen-2
Hardware-agnostic signal processing pipeline.

Handles:
- Filtering (bandpass, notch, high-pass, low-pass)
- Artifact rejection
- Re-referencing
- Resampling for different sampling rates
- Normalization
- Feature extraction
"""

import numpy as np
from scipy import signal
from scipy.interpolate import interp1d
from typing import Optional, Tuple, List
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ProcessingConfig:
    """Signal processing configuration"""
    # Filtering
    apply_bandpass: bool = True
    bandpass_low: float = 0.5  # Hz
    bandpass_high: float = 50.0  # Hz
    apply_notch: bool = True
    notch_freq: float = 60.0  # Hz (50 for Europe, 60 for US)
    filter_order: int = 4

    # Artifact rejection
    artifact_rejection: bool = True
    voltage_threshold: float = 200.0  # μV
    gradient_threshold: float = 50.0  # μV/sample

    # Re-referencing
    rereference: bool = True
    reference_type: str = "average"  # "average", "custom", "none"
    custom_reference_channels: Optional[List[int]] = None

    # Normalization
    normalize: bool = True
    normalization_method: str = "zscore"  # "zscore", "minmax", "robust"

    # Resampling
    target_sampling_rate: Optional[int] = None  # None = keep original


class UniversalProcessor:
    """
    Hardware-agnostic EEG signal processor.

    Works with any channel count and sampling rate, making it compatible
    with all ADS boards and OpenBCI.
    """

    def __init__(self, config: Optional[ProcessingConfig] = None):
        """
        Initialize processor.

        Args:
            config: Processing configuration
        """
        self.config = config or ProcessingConfig()

        # Design filters once
        self._bandpass_filter = None
        self._notch_filter = None

    def process_sample(
        self,
        data: np.ndarray,
        sampling_rate: int,
        previous_samples: Optional[np.ndarray] = None
    ) -> np.ndarray:
        """
        Process a single data sample or batch.

        Args:
            data: EEG data [n_samples, n_channels] or [n_channels]
            sampling_rate: Original sampling rate
            previous_samples: Previous samples for filtering continuity

        Returns:
            Processed data with same shape
        """
        # Ensure 2D
        if data.ndim == 1:
            data = data.reshape(1, -1)

        processed = data.copy()

        # 1. Filtering
        if self.config.apply_bandpass:
            processed = self._apply_bandpass(processed, sampling_rate)

        if self.config.apply_notch:
            processed = self._apply_notch(processed, sampling_rate)

        # 2. Artifact rejection
        if self.config.artifact_rejection:
            processed = self._reject_artifacts(processed)

        # 3. Re-referencing
        if self.config.rereference:
            processed = self._rereference(processed)

        # 4. Resampling
        if self.config.target_sampling_rate and self.config.target_sampling_rate != sampling_rate:
            processed = self._resample(processed, sampling_rate, self.config.target_sampling_rate)

        # 5. Normalization
        if self.config.normalize:
            processed = self._normalize(processed)

        return processed

    def _apply_bandpass(self, data: np.ndarray, fs: int) -> np.ndarray:
        """Apply bandpass filter"""
        try:
            nyquist = fs / 2
            low = self.config.bandpass_low / nyquist
            high = self.config.bandpass_high / nyquist

            # Ensure valid frequency range
            low = max(0.01, min(low, 0.99))
            high = max(low + 0.01, min(high, 0.99))

            b, a = signal.butter(self.config.filter_order, [low, high], btype='band')

            # Apply filter to each channel
            filtered = signal.filtfilt(b, a, data, axis=0)
            return filtered

        except Exception as e:
            logger.warning(f"Bandpass filter failed: {e}")
            return data

    def _apply_notch(self, data: np.ndarray, fs: int) -> np.ndarray:
        """Apply notch filter for power line interference"""
        try:
            # Notch filter at 50/60 Hz
            Q = 30.0  # Quality factor
            w0 = self.config.notch_freq / (fs / 2)

            if w0 >= 1.0:
                return data  # Can't filter above Nyquist

            b, a = signal.iirnotch(w0, Q)
            filtered = signal.filtfilt(b, a, data, axis=0)
            return filtered

        except Exception as e:
            logger.warning(f"Notch filter failed: {e}")
            return data

    def _reject_artifacts(self, data: np.ndarray) -> np.ndarray:
        """
        Detect and handle artifacts.

        Args:
            data: EEG data

        Returns:
            Data with artifacts marked (NaN) or interpolated
        """
        cleaned = data.copy()

        # Voltage threshold
        voltage_mask = np.abs(cleaned) > self.config.voltage_threshold
        if np.any(voltage_mask):
            logger.debug(f"Voltage artifacts detected: {np.sum(voltage_mask)} samples")
            cleaned[voltage_mask] = np.nan

        # Gradient threshold (rapid changes)
        if len(cleaned) > 1:
            gradients = np.diff(cleaned, axis=0)
            gradient_mask = np.abs(gradients) > self.config.gradient_threshold
            if np.any(gradient_mask):
                logger.debug(f"Gradient artifacts detected: {np.sum(gradient_mask)} samples")
                # Mark following sample as artifact
                gradient_mask = np.vstack([gradient_mask, np.zeros((1, cleaned.shape[1]), dtype=bool)])
                cleaned[gradient_mask] = np.nan

        # Interpolate NaN values
        for ch in range(cleaned.shape[1]):
            if np.any(np.isnan(cleaned[:, ch])):
                valid_idx = ~np.isnan(cleaned[:, ch])
                if np.sum(valid_idx) > 1:
                    interp_func = interp1d(
                        np.where(valid_idx)[0],
                        cleaned[valid_idx, ch],
                        kind='linear',
                        fill_value='extrapolate'
                    )
                    nan_idx = np.where(~valid_idx)[0]
                    cleaned[nan_idx, ch] = interp_func(nan_idx)

        return cleaned

    def _rereference(self, data: np.ndarray) -> np.ndarray:
        """
        Re-reference EEG data.

        Args:
            data: EEG data [n_samples, n_channels]

        Returns:
            Re-referenced data
        """
        if self.config.reference_type == "average":
            # Common average reference
            reference = np.mean(data, axis=1, keepdims=True)
            return data - reference

        elif self.config.reference_type == "custom":
            # Custom reference channels
            if self.config.custom_reference_channels:
                reference = np.mean(data[:, self.config.custom_reference_channels], axis=1, keepdims=True)
                return data - reference

        return data  # No re-referencing

    def _resample(self, data: np.ndarray, original_fs: int, target_fs: int) -> np.ndarray:
        """
        Resample data to target sampling rate.

        Args:
            data: EEG data
            original_fs: Original sampling rate
            target_fs: Target sampling rate

        Returns:
            Resampled data
        """
        if original_fs == target_fs:
            return data

        try:
            # Calculate new number of samples
            num_samples = int(len(data) * target_fs / original_fs)

            # Resample each channel
            resampled = signal.resample(data, num_samples, axis=0)
            return resampled

        except Exception as e:
            logger.warning(f"Resampling failed: {e}")
            return data

    def _normalize(self, data: np.ndarray) -> np.ndarray:
        """
        Normalize EEG data.

        Args:
            data: EEG data

        Returns:
            Normalized data
        """
        if self.config.normalization_method == "zscore":
            # Z-score normalization per channel
            mean = np.mean(data, axis=0, keepdims=True)
            std = np.std(data, axis=0, keepdims=True) + 1e-9
            return (data - mean) / std

        elif self.config.normalization_method == "minmax":
            # Min-max normalization to [0, 1]
            min_val = np.min(data, axis=0, keepdims=True)
            max_val = np.max(data, axis=0, keepdims=True)
            range_val = max_val - min_val + 1e-9
            return (data - min_val) / range_val

        elif self.config.normalization_method == "robust":
            # Robust normalization using median and IQR
            median = np.median(data, axis=0, keepdims=True)
            q75 = np.percentile(data, 75, axis=0, keepdims=True)
            q25 = np.percentile(data, 25, axis=0, keepdims=True)
            iqr = q75 - q25 + 1e-9
            return (data - median) / iqr

        return data

    def extract_features(self, data: np.ndarray, fs: int) -> Dict[str, np.ndarray]:
        """
        Extract features from EEG data.

        Args:
            data: EEG data [n_samples, n_channels]
            fs: Sampling rate

        Returns:
            Dictionary of features
        """
        features = {}

        # Time-domain features
        features['mean'] = np.mean(data, axis=0)
        features['std'] = np.std(data, axis=0)
        features['variance'] = np.var(data, axis=0)
        features['rms'] = np.sqrt(np.mean(data ** 2, axis=0))
        features['peak_to_peak'] = np.ptp(data, axis=0)

        # Frequency-domain features
        freqs, psd = signal.welch(data, fs=fs, nperseg=min(256, len(data)), axis=0)

        # Band powers
        bands = {
            'delta': (0.5, 4),
            'theta': (4, 8),
            'alpha': (8, 13),
            'beta': (13, 30),
            'gamma': (30, 50),
        }

        for band_name, (f_low, f_high) in bands.items():
            band_idx = np.where((freqs >= f_low) & (freqs <= f_high))[0]
            if len(band_idx) > 0:
                features[f'{band_name}_power'] = np.mean(psd[band_idx, :], axis=0)
            else:
                features[f'{band_name}_power'] = np.zeros(data.shape[1])

        # Spectral edge frequency (95th percentile)
        cumsum_psd = np.cumsum(psd, axis=0)
        total_power = cumsum_psd[-1, :]
        sef_idx = np.argmax(cumsum_psd >= 0.95 * total_power, axis=0)
        features['spectral_edge_freq'] = freqs[sef_idx]

        return features
