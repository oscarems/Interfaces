"""Fourier-series GIF generation (no GUI dependencies)."""
import os
import random

import cv2
import imageio
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from scipy.spatial import cKDTree


def order_closed_curve(px, py):
    """Greedy nearest-neighbour ordering (KD-tree) into a closed curve.

    Starts at the first point sorted by (X asc, Y desc). If no unvisited point
    is found nearby, falls back to the globally nearest unvisited point.
    """
    n = len(px)
    order = np.lexsort((-py, px))
    pts = np.column_stack((px[order], py[order]))
    tree = cKDTree(pts)
    visited = np.zeros(n, dtype=bool)
    visited[0] = True
    seq = np.empty(n + 1, dtype=np.int64)
    seq[0] = 0
    cur = 0
    for s in range(1, n):
        k = min(8, n)
        while True:
            _, idx = tree.query(pts[cur], k=k)
            idx = np.atleast_1d(idx)
            idx = idx[idx < n]
            free = idx[~visited[idx]]
            if len(free) or k >= n:
                break
            k = min(k * 4, n)
        if len(free) == 0:
            free = np.flatnonzero(~visited)
            d = np.hypot(*(pts[free] - pts[cur]).T)
            cur = free[np.argmin(d)]
        else:
            cur = free[0]
        visited[cur] = True
        seq[s] = cur
    seq[n] = 0
    return pts[seq]


def extract_edge_points(filename):
    """Load an image and return centred edge points (px, py)."""
    original = cv2.imread(filename, 1)
    if original is None:
        raise ValueError(f'Cannot read image: {filename}')
    gris = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
    gaussiana = cv2.GaussianBlur(gris, (5, 5), 0)
    _, tresh = cv2.threshold(
        gaussiana, 254, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    c = tresh[1:-1, 1:-1]
    mask = (c > 250) & ((tresh[1:-1, :-2] != tresh[1:-1, 2:]) |
                        (tresh[:-2, 1:-1] != tresh[2:, 1:-1]))
    ys, xs = np.nonzero(mask)
    if len(xs) < 3:
        raise ValueError('No edges were found in the image.')
    px = (xs + 1).astype(float)
    py = (ys + 1).astype(float)
    px -= px.mean()
    py = -(py - py.mean())
    return px, py


def fourier_curve(curve, orden, fps, duration):
    """Return (N_x, N_y, V_x, V_y): the traced curve and the arrow tips."""
    fc = curve[:, 0] + 1j * curve[:, 1]
    n = len(fc)
    m = int(max(1, min(orden, n // 2)))
    freqs = np.arange(-m, m)
    coef = np.fft.fft(fc)[freqs % n]

    nframes = int(fps * duration)
    time = np.linspace(0, 1, nframes)
    terms = coef[None, :] * np.exp(2j * np.pi * np.outer(time, freqs))
    cum = np.cumsum(terms, axis=1) / n
    zero = np.zeros((nframes, 1))
    return (cum[:, -1].real, cum[:, -1].imag,
            np.hstack((zero, cum.real)), np.hstack((zero, cum.imag)))


def generate_gif(filename, bc, fc, arrows, orden, fps, duration,
                 progress=None, out_dir=None):
    """Generate Frames/*.png and movie.gif; return the number of frames.

    filename: image path        bc: background colour (list, 0-1)
    fc: border colours (list)   arrows: arrow colour (list, 0-1)
    orden: number of frequencies   fps / duration: GIF timing
    progress: optional callable(i, total) called after each frame
    out_dir: directory for Frames/ and movie.gif (default: cwd)
    """
    base = out_dir if out_dir else '.'
    frames_dir = os.path.join(base, 'Frames')
    os.makedirs(frames_dir, exist_ok=True)

    px, py = extract_edge_points(filename)
    curve = order_closed_curve(px, py)
    N_x, N_y, V_x, V_y = fourier_curve(curve, orden, fps, duration)
    nframes = len(N_x)

    # One reused Figure (Agg canvas, no pyplot -> nothing to leak)
    fig = Figure()
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_subplot(1, 1, 1)
    arrow_line, = ax.plot([], [], '->', alpha=0.25, color=arrows)
    trail, = ax.plot([], [])
    ax.axis('off')
    ax.set_xlim([N_x.min() - 10, N_x.max() + 10])
    ax.set_ylim([N_y.min() - 10, N_y.max() + 10])
    fig.patch.set_facecolor('black' if len(bc) == 0 else bc)

    imgs = []
    for i in range(nframes):
        arrow_line.set_data(V_x[i], V_y[i])
        if len(fc) == 0:
            trail.set_color((random.random(), random.random(),
                             random.random(), 1))
        else:
            trail.set_color(fc[i % len(fc)])
        trail.set_data(N_x[:i], N_y[:i])
        canvas.draw()
        rgb = np.asarray(canvas.buffer_rgba())[:, :, :3].copy()
        imgs.append(rgb)
        cv2.imwrite(os.path.join(frames_dir, f't{i:04d}.png'),
                    rgb[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if progress is not None:
            progress(i + 1, nframes)

    imageio.mimsave(os.path.join(base, 'movie.gif'), imgs, duration=1 / fps)
    return nframes
