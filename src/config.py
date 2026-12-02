"""Shared constants and paths."""
import os

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.dirname(SRC_DIR)
README_PATH = os.path.join(ROOT_DIR, 'README.txt')
FRAMES_DIR = os.path.join(ROOT_DIR, 'Frames')
GIF_PATH = os.path.join(ROOT_DIR, 'movie.gif')

DEFAULT_ORDER, DEFAULT_FPS, DEFAULT_DURATION = 300, 10, 20
PREVIEW_SIZE = (320, 320)
GIF_SIZE = (400, 400)
PREFERRED_FONT = 'Leelawadee UI Semilight'
