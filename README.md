# Fourier Series GIF Interface

Tkinter interface that generates a GIF animation of an image's borders using Fourier Series.
Author: Oscar Mejia

## Structure

```
.
├── src/interface.py   # Application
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

Run from the repository root (the app reads `README.txt` and writes `Frames/` and `movie.gif` relative to the current directory):

```
python src/interface.py
```

See `README.txt` for the step-by-step usage.
