# How the calculation works

This document describes what `src/fourier.py` does, step by step, to turn an
image into an animation of rotating arrows (epicycles) that redraw its outline.

```
image ──► edge pixels ──► ordered closed curve ──► DFT coefficients ──► arrows per frame ──► GIF
        extract_edge_points   order_closed_curve      fourier_curve         generate_gif
```

## 1. Edge extraction — `extract_edge_points`

1. Read the image and convert it to grayscale.
2. Smooth it with a 5×5 Gaussian blur to remove noise.
3. Binarize with **Otsu's method** (`THRESH_BINARY_INV + THRESH_OTSU`). Otsu
   picks the threshold automatically (the fixed value `254` is ignored), and
   the inverse mode makes dark shapes on a light background the foreground.
4. A pixel is an **edge pixel** when it is foreground and its left/right
   neighbours differ, or its top/bottom neighbours differ (a 4-neighbour
   boundary test).
5. The pixels `(x, y)` are centred on their mean and `y` is flipped so the
   image appears upright in a mathematical (y-up) plane:

   ```
   x ← x − mean(x)        y ← −(y − mean(y))
   ```

If fewer than 3 edge pixels are found, an error is raised. This is why images
with clear, high-contrast borders work best.

## 2. Ordering the points into a closed curve — `order_closed_curve`

Edge pixels come out unordered, but a Fourier series needs a *path*. The code
builds one with a greedy nearest-neighbour walk:

1. Sort points by `x` ascending, then `y` descending; the first one is the
   start.
2. Index all points in a **KD-tree** (`scipy.spatial.cKDTree`).
3. From the current point, query the `k = 8` nearest points and move to the
   closest one not yet visited. If all `k` were visited, grow `k` ×4 and retry.
4. If no neighbour is free even with `k = n`, jump to the globally nearest
   unvisited point (this is what produces straight "jumps" between separate
   contours).
5. Append the start point at the end to **close the curve**.

The result is `N = n + 1` points. This is a heuristic, not a true shortest
tour, so images with several disconnected shapes or very thick lines may give
extra connecting strokes.

## 3. Fourier series — `fourier_curve`

Each point is treated as a complex number:

```
f[j] = x[j] + i·y[j],      j = 0 … N−1
```

### Coefficients

The discrete Fourier transform gives one coefficient per frequency:

```
c_k = Σ_j f[j] · e^(−2πi·jk/N)        (computed with np.fft.fft)
```

Only `2m` frequencies are kept, where

```
m = min(order, N // 2)        freqs k = −m, −m+1, …, m−1
```

so **Order** is the number of arrows *per rotation direction*; the animation
uses `2·order` arrows in total. Negative frequencies are read from the FFT
output with `k mod N`. A higher order reproduces more detail; a lower order
gives a smoother, more abstract outline.

### Reconstruction

The curve is rebuilt as a sum of rotating vectors (arrows):

```
z(t) = (1/N) · Σ_k c_k · e^(2πi·k·t),      t ∈ [0, 1]
```

- `|c_k| / N` is the **length** of arrow `k`.
- `arg(c_k)` is its **starting angle**.
- `k` is its **speed**: it makes `k` full turns while `t` goes from 0 to 1
  (negative `k` rotates the opposite way).

### Sampling over time

`nframes = fps · duration` and `t = linspace(0, 1, nframes)`, so the whole
outline is drawn exactly once over the animation, ending where it began.

For every frame the arrows are chained head-to-tail:

```
tip_p(t) = (1/N) · Σ_{k = −m}^{p} c_k · e^(2πi·k·t)       (cumulative sum)
```

The function returns:

| Output | Meaning |
|--------|---------|
| `N_x, N_y` | Real/imaginary part of the last tip, `z(t)`: the point being traced |
| `V_x, V_y` | Every intermediate tip per frame (starting at the origin): the arrows |

Arrows are chained in frequency order `−m … m−1` (not sorted by length), so the
drawn arrow chain is not the classic largest-first epicycle layout, but the
final tip is the same.

Cost is `O(nframes · 2·order)` time and memory for the term matrix.

## 4. Rendering — `generate_gif`

- A single Matplotlib figure (Agg backend, no `pyplot`) is reused for every
  frame. Axes are hidden; limits are the extent of the traced curve ± 10.
- Frame `i` draws the arrow chain at `V[i]` (semi-transparent, arrow colour)
  and the trail `N[:i]` traced so far.
- **Trail colour:** if border colours were chosen, frame `i` uses
  `colors[i mod len(colors)]` (the whole trail takes that frame's colour, so
  colours cycle over time); otherwise a random colour is picked per frame.
- Each frame is saved as `Frames/tNNNN.png` and collected in memory.
- Frames are written to `movie.gif` with `duration = 1 / fps` seconds each.

## Parameter cheat sheet

| Parameter | Effect | Cost |
|-----------|--------|------|
| Order | More arrows → sharper outline | Linear in order |
| FPS | Smoothness of motion | Linear in frames |
| Duration | Length of one full drawing | Linear in frames |

Total frames = `FPS × Duration`; the number of edge pixels `N` mainly affects
the ordering and FFT steps, not the per-frame cost.
