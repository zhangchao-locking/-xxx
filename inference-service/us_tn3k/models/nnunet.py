"""Plain U-Net (TN3K nnUNet-style) — inference only."""

import torch
import torch.nn as nn


class PlainUNet(nn.Module):
    def __init__(self, in_channels=1, out_channels=2, features=None):
        super().__init__()
        features = features or [32, 64, 128, 256, 512, 512, 512]
        self.encoder = nn.ModuleList()
        for i, feature in enumerate(features):
            inc = in_channels if i == 0 else features[i - 1]
            self.encoder.append(self._conv_block(inc, feature))
        self.pool = nn.MaxPool2d(kernel_size=2, stride=2)
        self.decoder = nn.ModuleList()
        for i in range(len(features) - 2, -1, -1):
            self.decoder.append(nn.ConvTranspose2d(features[i + 1], features[i], kernel_size=2, stride=2))
            self.decoder.append(self._conv_block(features[i] * 2, features[i]))
        self.final_conv = nn.Conv2d(features[0], out_channels, kernel_size=1)

    def _conv_block(self, in_channels, out_channels):
        return nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1),
            nn.InstanceNorm2d(out_channels),
            nn.LeakyReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1),
            nn.InstanceNorm2d(out_channels),
            nn.LeakyReLU(inplace=True),
        )

    def forward(self, x):
        skip_connections = []
        for i, down in enumerate(self.encoder):
            x = down(x)
            if i != len(self.encoder) - 1:
                skip_connections.append(x)
                x = self.pool(x)
        for i, up in enumerate(self.decoder):
            if i % 2 == 0:
                x = up(x)
                skip = skip_connections.pop()
                if x.shape != skip.shape:
                    x = nn.functional.interpolate(x, size=skip.shape[2:], mode="bilinear", align_corners=True)
                x = torch.cat((skip, x), dim=1)
            else:
                x = up(x)
        return self.final_conv(x)