##
# Project:  Animations using Fourier Series
# Author: Oscar Mejia
#
# Aims: Interface that lets the user import an image, edit the colors of the
#       background, borders and arrows, and generate a GIF of the animation.
# Based on: https://www.youtube.com/watch?v=r6sGWTCMz2k&t=1337s
# Acknowledgements: Mariana Moreno and Angel Hurtado
#
# Modules: config.py (paths/constants), fourier.py (GIF generation),
#          ui.py (CustomTkinter interface)
##
import customtkinter as ctk

from ui import App


def main():
    root = ctk.CTk()
    App(root)
    root.mainloop()


if __name__ == '__main__':
    main()
