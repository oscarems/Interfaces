# Fourier Series GIF Interface

CustomTkinter interface (modern dark/light UI) that generates a GIF animation of an image's borders using Fourier Series.
Author: Oscar Mejia

## Structure

```
.
├── src/interface.py   # Entry point
├── src/ui.py          # CustomTkinter interface (modern dark/light UI)
├── src/fourier.py     # Edge extraction, Fourier series, GIF generation
├── src/config.py      # Paths and defaults
├── docs/CALCULATION.md # How the Fourier calculation works
├── assets/Tesla.png   # Sample image
├── requirements.txt
└── README.txt         # Usage notes (shown inside the app)
```

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Linux/macOS: `source .venv/bin/activate`

## Run

Run from the repository root (the app reads `README.txt` and writes `Frames/` and `movie.gif` in the repo root):

```
python src/interface.py
```

See `README.txt` for the step-by-step usage.

## How it works

See [docs/CALCULATION.md](docs/CALCULATION.md) for the math and the pipeline (edge extraction, curve ordering, Fourier coefficients, frame rendering).
