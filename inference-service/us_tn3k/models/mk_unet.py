"""MK-UNet (TN3K) — inference only."""

import torch
import torch.nn as nn


class MKConvBlock(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.branch_channels = out_channels // 3
        remainder = out_channels % 3
        self.branch1 = nn.Conv2d(
            in_channels, self.branch_channels + (1 if remainder >= 1 else 0), kernel_size=3, padding=1
        )
        self.branch2 = nn.Conv2d(
            in_channels, self.branch_channels + (1 if remainder >= 2 else 0), kernel_size=5, padding=2
        )
        self.branch3 = nn.Conv2d(in_channels, self.branch_channels, kernel_size=7, padding=3)
        self.fusion = nn.Conv2d(out_channels, out_channels, kernel_size=1)
        self.norm1 = nn.InstanceNorm2d(out_channels)
        self.relu1 = nn.LeakyReLU(inplace=True)
        self.conv = nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1)
        self.norm2 = nn.InstanceNorm2d(out_channels)
        self.relu2 = nn.LeakyReLU(inplace=True)

    def forward(self, x):
        out = torch.cat([self.branch1(x), self.branch2(x), self.branch3(x)], dim=1)
        out = self.relu1(self.norm1(self.fusion(out)))
        out = self.relu2(self.norm2(self.conv(out)))
        return out


class MKUNet(nn.Module):
    def __init__(self, in_channels=1, out_channels=2, features=None):
        super().__init__()
        features = features or [32, 64, 128, 256, 512]
        self.encoder = nn.ModuleList()
        for i, feature in enumerate(features):
            inc = in_channels if i == 0 else features[i - 1]
            self.encoder.append(MKConvBlock(inc, feature))
        self.pool = nn.MaxPool2d(kernel_size=2, stride=2)
        self.decoder = nn.ModuleList()
        for i in range(len(features) - 2, -1, -1):
            self.decoder.append(nn.ConvTranspose2d(features[i + 1], features[i], kernel_size=2, stride=2))
            self.decoder.append(MKConvBlock(features[i] * 2, features[i]))
        self.final_conv = nn.Conv2d(features[0], out_channels, kernel_size=1)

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