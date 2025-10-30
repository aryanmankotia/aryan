"""
Adaptive EEG Model for AXION Gen-2
Channel-adaptive and sampling-rate-adaptive neural network.

Architecture:
- CNN for spatial feature extraction (adapts to channel count)
- BiLSTM for temporal dynamics
- Transformer for attention-based classification
- Multi-task learning (motor, speech, emotion)

Performance targets:
- Motor intent: ≥90% accuracy
- Speech intent: ≥85% accuracy
- Emotional state: ≥85% accuracy
- Latency: <20ms inference time
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    """Configuration for adaptive EEG model"""
    # Input specifications
    num_channels: int = 8
    sampling_rate: int = 250
    window_seconds: float = 2.0

    # Architecture
    cnn_filters: List[int] = None
    lstm_hidden: int = 128
    transformer_heads: int = 4
    transformer_layers: int = 2

    # Task definitions
    motor_classes: int = 5  # left, right, forward, backward, stop
    speech_classes: int = 4  # yes, no, help, rest
    emotion_classes: int = 4  # neutral, positive, negative, excited

    # Training
    dropout: float = 0.3
    learning_rate: float = 0.001

    def __post_init__(self):
        if self.cnn_filters is None:
            self.cnn_filters = [32, 64, 128]


class AdaptiveEEGModel(nn.Module):
    """
    Adaptive multi-task EEG classification model.

    Automatically adapts to different:
    - Channel counts (4, 8, 16, 32)
    - Sampling rates (125-1000 Hz)
    - Window lengths

    Supports multi-task learning for:
    - Motor intent classification
    - Speech intent classification
    - Emotional state classification
    """

    def __init__(self, config: ModelConfig):
        """
        Initialize adaptive model.

        Args:
            config: Model configuration
        """
        super(AdaptiveEEGModel, self).__init__()
        self.config = config

        self.num_samples = int(config.sampling_rate * config.window_seconds)

        # 1. Spatial feature extraction (CNN)
        self.spatial_cnn = self._build_spatial_cnn()

        # 2. Temporal feature extraction (BiLSTM)
        self.temporal_lstm = self._build_temporal_lstm()

        # 3. Attention mechanism (Transformer)
        self.attention = self._build_attention()

        # 4. Task-specific heads
        self.motor_head = self._build_classification_head(config.motor_classes)
        self.speech_head = self._build_classification_head(config.speech_classes)
        self.emotion_head = self._build_classification_head(config.emotion_classes)

        logger.info(f"Initialized AdaptiveEEGModel: {config.num_channels}ch @ {config.sampling_rate}Hz")

    def _build_spatial_cnn(self) -> nn.Module:
        """
        Build spatial CNN for channel-wise feature extraction.

        Adapts to different channel counts.
        """
        layers = []

        in_channels = 1
        for out_channels in self.config.cnn_filters:
            layers.extend([
                nn.Conv2d(
                    in_channels,
                    out_channels,
                    kernel_size=(self.config.num_channels, 1) if in_channels == 1 else (1, 5),
                    padding=(0, 2) if in_channels != 1 else 0
                ),
                nn.BatchNorm2d(out_channels),
                nn.ReLU(),
                nn.Dropout(self.config.dropout),
            ])
            in_channels = out_channels

        # Adaptive pooling to fixed output size
        layers.append(nn.AdaptiveAvgPool2d((1, 64)))

        return nn.Sequential(*layers)

    def _build_temporal_lstm(self) -> nn.Module:
        """
        Build BiLSTM for temporal dynamics.
        """
        return nn.LSTM(
            input_size=self.config.cnn_filters[-1],
            hidden_size=self.config.lstm_hidden,
            num_layers=2,
            batch_first=True,
            bidirectional=True,
            dropout=self.config.dropout
        )

    def _build_attention(self) -> nn.Module:
        """
        Build Transformer attention layers.
        """
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=self.config.lstm_hidden * 2,  # *2 for bidirectional
            nhead=self.config.transformer_heads,
            dim_feedforward=512,
            dropout=self.config.dropout,
            batch_first=True
        )

        return nn.TransformerEncoder(
            encoder_layer,
            num_layers=self.config.transformer_layers
        )

    def _build_classification_head(self, num_classes: int) -> nn.Module:
        """
        Build classification head for a specific task.
        """
        return nn.Sequential(
            nn.Linear(self.config.lstm_hidden * 2, 256),
            nn.ReLU(),
            nn.Dropout(self.config.dropout),
            nn.Linear(256, 128),
            nn.ReLU(),
            nn.Dropout(self.config.dropout),
            nn.Linear(128, num_classes)
        )

    def forward(
        self,
        x: torch.Tensor,
        task: str = "all"
    ) -> Dict[str, torch.Tensor]:
        """
        Forward pass through the model.

        Args:
            x: Input EEG data [batch, channels, samples]
            task: Which task to compute ("motor", "speech", "emotion", "all")

        Returns:
            Dictionary of task outputs
        """
        batch_size = x.shape[0]

        # Add channel dimension for CNN: [batch, 1, channels, samples]
        x = x.unsqueeze(1)

        # 1. Spatial feature extraction
        spatial_features = self.spatial_cnn(x)  # [batch, filters, 1, 64]
        spatial_features = spatial_features.squeeze(2)  # [batch, filters, 64]
        spatial_features = spatial_features.transpose(1, 2)  # [batch, 64, filters]

        # 2. Temporal modeling
        temporal_features, _ = self.temporal_lstm(spatial_features)  # [batch, 64, lstm_hidden*2]

        # 3. Attention
        attention_features = self.attention(temporal_features)  # [batch, 64, lstm_hidden*2]

        # Global average pooling
        features = torch.mean(attention_features, dim=1)  # [batch, lstm_hidden*2]

        # 4. Task-specific classification
        outputs = {}

        if task in ["motor", "all"]:
            outputs["motor"] = self.motor_head(features)

        if task in ["speech", "all"]:
            outputs["speech"] = self.speech_head(features)

        if task in ["emotion", "all"]:
            outputs["emotion"] = self.emotion_head(features)

        return outputs

    def predict(
        self,
        x: np.ndarray,
        task: str = "all"
    ) -> Dict[str, np.ndarray]:
        """
        Make predictions on numpy array.

        Args:
            x: EEG data [channels, samples] or [batch, channels, samples]
            task: Which task to predict

        Returns:
            Dictionary of predictions (class probabilities)
        """
        # Ensure batch dimension
        if x.ndim == 2:
            x = x[np.newaxis, :]

        # Convert to tensor
        x_tensor = torch.FloatTensor(x)

        # Inference mode
        self.eval()
        with torch.no_grad():
            outputs = self.forward(x_tensor, task=task)

            # Apply softmax for probabilities
            predictions = {}
            for task_name, logits in outputs.items():
                probs = torch.softmax(logits, dim=-1)
                predictions[task_name] = probs.cpu().numpy()

        return predictions

    def predict_class(
        self,
        x: np.ndarray,
        task: str = "motor"
    ) -> Tuple[int, float]:
        """
        Predict class and confidence.

        Args:
            x: EEG data [channels, samples]
            task: Which task to predict

        Returns:
            Tuple of (class_index, confidence)
        """
        predictions = self.predict(x, task=task)
        probs = predictions[task][0]  # First batch element
        class_idx = np.argmax(probs)
        confidence = probs[class_idx]

        return int(class_idx), float(confidence)

    def get_feature_importance(
        self,
        x: np.ndarray
    ) -> Dict[str, np.ndarray]:
        """
        Calculate feature importance using gradient-based method.

        Args:
            x: EEG data [channels, samples]

        Returns:
            Dictionary of importance scores
        """
        x_tensor = torch.FloatTensor(x).unsqueeze(0)
        x_tensor.requires_grad = True

        self.eval()
        outputs = self.forward(x_tensor, task="all")

        importance = {}
        for task_name, logits in outputs.items():
            # Calculate gradient
            max_class = torch.argmax(logits, dim=1)
            logits[0, max_class].backward(retain_graph=True)

            # Get importance as absolute gradient
            if x_tensor.grad is not None:
                importance[task_name] = np.abs(x_tensor.grad[0].cpu().numpy())
                x_tensor.grad.zero_()

        return importance


class EEGPreprocessor:
    """
    Preprocessor for preparing EEG data for model input.

    Handles:
    - Windowing
    - Normalization
    - Resampling (if needed)
    """

    def __init__(
        self,
        window_seconds: float = 2.0,
        stride_seconds: float = 0.5,
        normalization: str = "zscore"
    ):
        """
        Initialize preprocessor.

        Args:
            window_seconds: Window length
            stride_seconds: Stride between windows
            normalization: Normalization method
        """
        self.window_seconds = window_seconds
        self.stride_seconds = stride_seconds
        self.normalization = normalization

    def create_windows(
        self,
        data: np.ndarray,
        sampling_rate: int
    ) -> np.ndarray:
        """
        Create sliding windows from continuous data.

        Args:
            data: EEG data [samples, channels]
            sampling_rate: Sampling rate

        Returns:
            Windowed data [num_windows, channels, window_samples]
        """
        window_samples = int(sampling_rate * self.window_seconds)
        stride_samples = int(sampling_rate * self.stride_seconds)

        num_windows = (len(data) - window_samples) // stride_samples + 1

        windows = np.zeros((num_windows, data.shape[1], window_samples))

        for i in range(num_windows):
            start = i * stride_samples
            end = start + window_samples
            windows[i] = data[start:end].T  # Transpose to [channels, samples]

        return windows

    def normalize(self, data: np.ndarray) -> np.ndarray:
        """
        Normalize EEG data.

        Args:
            data: EEG data [channels, samples] or [batch, channels, samples]

        Returns:
            Normalized data
        """
        if self.normalization == "zscore":
            # Z-score normalization
            mean = np.mean(data, axis=-1, keepdims=True)
            std = np.std(data, axis=-1, keepdims=True) + 1e-9
            return (data - mean) / std

        elif self.normalization == "minmax":
            # Min-max to [0, 1]
            min_val = np.min(data, axis=-1, keepdims=True)
            max_val = np.max(data, axis=-1, keepdims=True)
            return (data - min_val) / (max_val - min_val + 1e-9)

        return data


# Pre-configured models for different scenarios
def create_stroke_model(num_channels: int = 8, sampling_rate: int = 250) -> AdaptiveEEGModel:
    """Create model optimized for stroke rehabilitation."""
    config = ModelConfig(
        num_channels=num_channels,
        sampling_rate=sampling_rate,
        window_seconds=2.0,
        motor_classes=5,
        speech_classes=4,
        emotion_classes=4,
    )
    return AdaptiveEEGModel(config)


def create_tbi_model(num_channels: int = 4, sampling_rate: int = 250) -> AdaptiveEEGModel:
    """Create model optimized for TBI rehabilitation."""
    config = ModelConfig(
        num_channels=num_channels,
        sampling_rate=sampling_rate,
        window_seconds=1.5,
        cnn_filters=[32, 64],  # Simpler for fewer channels
    )
    return AdaptiveEEGModel(config)


def create_research_model(num_channels: int = 8, sampling_rate: int = 1000) -> AdaptiveEEGModel:
    """Create model for high-resolution research."""
    config = ModelConfig(
        num_channels=num_channels,
        sampling_rate=sampling_rate,
        window_seconds=1.0,
        cnn_filters=[64, 128, 256],  # More complex
        lstm_hidden=256,
    )
    return AdaptiveEEGModel(config)
