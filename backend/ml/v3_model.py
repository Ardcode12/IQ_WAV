"""
V3 modulation classifier: 1D residual CNN with Squeeze-and-Excitation attention.

This is a faithful reproduction of the architecture used to train
`best_modulation_model_v3.pth`. Layer names, dimensions, padding, strides and
bias settings must not change, otherwise the checkpoint will not load.
"""
from __future__ import annotations

import torch
import torch.nn as nn


class SEBlock(nn.Module):
    """Squeeze-and-Excitation channel attention (1x1 convolutions)."""

    def __init__(self, channels: int, reduction: int = 8):
        super().__init__()
        hidden = max(channels // reduction, 1)
        self.fc = nn.Sequential(
            nn.AdaptiveAvgPool1d(1),          # 0
            nn.Conv1d(channels, hidden, 1),   # 1
            nn.ReLU(inplace=True),            # 2
            nn.Conv1d(hidden, channels, 1),   # 3
            nn.Sigmoid(),                     # 4
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x * self.fc(x)


class ResidualBlockV3(nn.Module):
    def __init__(
        self,
        in_channels: int,
        out_channels: int,
        stride: int = 1,
        reduction: int = 8,
    ):
        super().__init__()

        self.conv1 = nn.Conv1d(
            in_channels, out_channels, kernel_size=7,
            stride=stride, padding=3, bias=False,
        )
        self.bn1 = nn.BatchNorm1d(out_channels)

        self.conv2 = nn.Conv1d(
            out_channels, out_channels, kernel_size=5,
            padding=2, bias=False,
        )
        self.bn2 = nn.BatchNorm1d(out_channels)

        self.se = SEBlock(out_channels, reduction=reduction)

        if in_channels != out_channels or stride != 1:
            self.shortcut = nn.Sequential(
                nn.Conv1d(
                    in_channels, out_channels, kernel_size=1,
                    stride=stride, bias=False,
                ),
                nn.BatchNorm1d(out_channels),
            )
        else:
            self.shortcut = nn.Identity()

        self.activation = nn.GELU()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        identity = self.shortcut(x)

        out = self.bn1(self.conv1(x))
        out = self.activation(out)

        out = self.bn2(self.conv2(out))
        out = self.se(out)

        out = out + identity
        out = self.activation(out)
        return out


class ModelV3(nn.Module):
    """
    Input : (batch, 4, 128)  -> I, Q, Magnitude, Phase-difference
    Output: (batch, num_classes) logits (no softmax applied).
    """

    def __init__(self, num_classes: int = 7):
        super().__init__()

        self.stem = nn.Sequential(
            nn.Conv1d(4, 64, kernel_size=7, padding=3, bias=False),
            nn.BatchNorm1d(64),
            nn.GELU(),
        )

        self.block1 = ResidualBlockV3(64, 64, stride=1, reduction=8)
        self.block2 = ResidualBlockV3(64, 128, stride=2, reduction=8)
        self.block3 = ResidualBlockV3(128, 256, stride=2, reduction=8)
        self.block4 = ResidualBlockV3(256, 384, stride=2, reduction=8)
        self.block5 = ResidualBlockV3(384, 512, stride=2, reduction=8)
        self.block6 = ResidualBlockV3(512, 512, stride=1, reduction=8)

        self.pool = nn.AdaptiveAvgPool1d(1)

        self.classifier = nn.Sequential(
            nn.Identity(),          # 0
            nn.Linear(512, 256),    # 1
            nn.LayerNorm(256),      # 2
            nn.GELU(),              # 3
            nn.Dropout(0.35),       # 4
            nn.Linear(256, 128),    # 5
            nn.GELU(),              # 6
            nn.Dropout(0.20),       # 7
            nn.Linear(128, num_classes),  # 8
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.stem(x)
        x = self.block1(x)
        x = self.block2(x)
        x = self.block3(x)
        x = self.block4(x)
        x = self.block5(x)
        x = self.block6(x)
        x = self.pool(x)
        x = torch.flatten(x, 1)
        return self.classifier(x)
