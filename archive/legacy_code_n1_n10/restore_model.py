"""Khâu 1b: model phục hồi ảnh ESP32 → giống scan. NAFNet bản nhỏ (Chen et al., 2022), tự cài đặt gọn.

Dùng chung cho train (Colab GPU) và suy luận (CPU/GPU).
"""
from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F


class LayerNorm2d(nn.Module):
    def __init__(self, c, eps=1e-6):
        super().__init__()
        self.w = nn.Parameter(torch.ones(c))
        self.b = nn.Parameter(torch.zeros(c))
        self.eps = eps

    def forward(self, x):
        mu = x.mean(1, keepdim=True)
        var = (x - mu).pow(2).mean(1, keepdim=True)
        x = (x - mu) / torch.sqrt(var + self.eps)
        return x * self.w[:, None, None] + self.b[:, None, None]


class SimpleGate(nn.Module):
    def forward(self, x):
        a, b = x.chunk(2, dim=1)
        return a * b


class NAFBlock(nn.Module):
    def __init__(self, c, dw_expand=2, ffn_expand=2):
        super().__init__()
        dw = c * dw_expand
        self.conv1 = nn.Conv2d(c, dw, 1)
        self.conv2 = nn.Conv2d(dw, dw, 3, padding=1, groups=dw)
        self.conv3 = nn.Conv2d(dw // 2, c, 1)
        self.sca = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Conv2d(dw // 2, dw // 2, 1))
        self.sg = SimpleGate()
        ffn = c * ffn_expand
        self.conv4 = nn.Conv2d(c, ffn, 1)
        self.conv5 = nn.Conv2d(ffn // 2, c, 1)
        self.norm1, self.norm2 = LayerNorm2d(c), LayerNorm2d(c)
        self.beta = nn.Parameter(torch.zeros(1, c, 1, 1))
        self.gamma = nn.Parameter(torch.zeros(1, c, 1, 1))

    def forward(self, inp):
        x = self.conv2(self.conv1(self.norm1(inp)))
        x = self.sg(x)
        x = self.conv3(x * self.sca(x))
        y = inp + x * self.beta
        x = self.conv5(self.sg(self.conv4(self.norm2(y))))
        return y + x * self.gamma


class NAFNet(nn.Module):
    """Đầu vào/ra RGB [0,1]. Kích thước ảnh vào phải chia hết cho 2**len(enc_blocks) (tự pad khi suy luận)."""

    # mặc định ~6,8M tham số: khoảng 10 giây/trang 1179x1616 trên CPU 4 luồng, dưới 0,1 giây trên GPU
    def __init__(self, width=32, enc_blocks=(1, 1, 1, 2), middle_blocks=2, dec_blocks=(1, 1, 1, 1)):
        super().__init__()
        self.intro = nn.Conv2d(3, width, 3, padding=1)
        self.ending = nn.Conv2d(width, 3, 3, padding=1)
        self.encoders, self.decoders, self.ups, self.downs = nn.ModuleList(), nn.ModuleList(), nn.ModuleList(), nn.ModuleList()
        c = width
        for n in enc_blocks:
            self.encoders.append(nn.Sequential(*[NAFBlock(c) for _ in range(n)]))
            self.downs.append(nn.Conv2d(c, 2 * c, 2, 2))
            c *= 2
        self.middle = nn.Sequential(*[NAFBlock(c) for _ in range(middle_blocks)])
        for n in dec_blocks:
            self.ups.append(nn.Sequential(nn.Conv2d(c, c * 2, 1, bias=False), nn.PixelShuffle(2)))
            c //= 2
            self.decoders.append(nn.Sequential(*[NAFBlock(c) for _ in range(n)]))
        self.pad = 2 ** len(enc_blocks)

    def forward(self, inp):
        _, _, h, w = inp.shape
        ph, pw = (-h) % self.pad, (-w) % self.pad
        x0 = F.pad(inp, (0, pw, 0, ph), mode="replicate")
        x = self.intro(x0)
        skips = []
        for enc, down in zip(self.encoders, self.downs):
            x = enc(x)
            skips.append(x)
            x = down(x)
        x = self.middle(x)
        for dec, up, skip in zip(self.decoders, self.ups, reversed(skips)):
            x = dec(up(x) + skip)
        x = self.ending(x) + x0
        return x[:, :, :h, :w]


def ssim(x, y, C1=0.01 ** 2, C2=0.03 ** 2):
    """SSIM trên ảnh [0,1], cửa sổ Gauss 11, tính trên kênh xám."""
    def gray(t):
        return (0.299 * t[:, 0:1] + 0.587 * t[:, 1:2] + 0.114 * t[:, 2:3])
    x, y = gray(x), gray(y)
    g = torch.exp(-((torch.arange(11, device=x.device) - 5) ** 2) / (2 * 1.5 ** 2))
    g = (g / g.sum())
    k = (g[:, None] * g[None, :])[None, None]
    mu_x, mu_y = F.conv2d(x, k, padding=5), F.conv2d(y, k, padding=5)
    sxx = F.conv2d(x * x, k, padding=5) - mu_x ** 2
    syy = F.conv2d(y * y, k, padding=5) - mu_y ** 2
    sxy = F.conv2d(x * y, k, padding=5) - mu_x * mu_y
    m = ((2 * mu_x * mu_y + C1) * (2 * sxy + C2)) / ((mu_x ** 2 + mu_y ** 2 + C1) * (sxx + syy + C2))
    return m.mean()


def psnr(x, y):
    mse = F.mse_loss(x.clamp(0, 1), y).clamp_min(1e-10)
    return 10 * torch.log10(1 / mse)


@torch.no_grad()
def restore_image(model, img_bgr, device="cpu", tile=None):
    """img_bgr: numpy uint8 HxWx3 (OpenCV). Trả về numpy uint8 BGR."""
    import numpy as np
    x = torch.from_numpy(img_bgr[..., ::-1].copy()).permute(2, 0, 1).float().div(255)[None].to(device)
    y = model(x).clamp(0, 1)[0].permute(1, 2, 0).cpu().numpy()
    return (y[..., ::-1] * 255 + 0.5).astype(np.uint8)
