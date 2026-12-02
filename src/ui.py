"""CustomTkinter user interface (modern dark/light look)."""
import glob
import os
import queue
import threading
import tkinter
from dataclasses import dataclass, field
from tkinter import colorchooser
from tkinter import filedialog as fd
from tkinter import messagebox as MessageBox

import customtkinter as ctk
from PIL import Image, ImageSequence

from config import (DEFAULT_DURATION, DEFAULT_FPS, DEFAULT_ORDER, FRAMES_DIR,
                    GIF_PATH, GIF_SIZE, PREVIEW_SIZE, README_PATH, ROOT_DIR)
from fourier import generate_gif

ACCENT = ('#6d5ef5', '#7c6cff')
ACCENT_HOVER = ('#5a4be0', '#6a59f0')
CARD = ('#ffffff', '#16161d')
SURFACE = ('#f1f2f7', '#0d0d12')
MUTED = ('#6b6f80', '#8a8fa3')
BORDER = ('#e1e3ec', '#262633')
DANGER = '#ff5d6c'
SUCCESS = '#34d399'

ctk.set_appearance_mode('dark')
ctk.set_default_color_theme('blue')


@dataclass
class AppState:
    filename: str = ''
    bg_rgb: tuple = None          # (r, g, b) 0-255; None -> black
    bg_hex: str = '#000000'
    arrows_rgb: tuple = None      # None -> white
    arrows_hex: str = '#ffffff'
    border_colors: list = field(default_factory=list)


def hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Card(ctk.CTkFrame):
    """Rounded surface with a small uppercase title."""

    def __init__(self, master, title, **kw):
        super().__init__(master, corner_radius=16, fg_color=CARD,
                         border_width=1, border_color=BORDER, **kw)
        self.columnconfigure(0, weight=1)
        ctk.CTkLabel(self, text=title.upper(), text_color=MUTED,
                     font=ctk.CTkFont(size=11, weight='bold')).grid(
            row=0, column=0, sticky='w', padx=16, pady=(14, 6))


class App:
    def __init__(self, root):
        self.root = root
        self.state = AppState()
        self.queue = queue.Queue()
        self.worker = None
        self.anim_job = None
        self.gif_frames = []
        self.gif_images = {}
        self.gif_delay = 100

        root.title('Fourier Studio')
        root.geometry('1100x720')
        root.minsize(980, 640)
        root.configure(fg_color=SURFACE)
        self.build()
        self.root.after(100, self.poll_queue)

    # ---------------- layout ----------------
    def build(self):
        root = self.root
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        side = ctk.CTkScrollableFrame(root, width=340, fg_color='transparent',
                                      corner_radius=0)
        side.grid(row=0, column=0, sticky='ns', padx=(16, 8), pady=16)
        side.columnconfigure(0, weight=1)
        main = ctk.CTkFrame(root, fg_color='transparent')
        main.grid(row=0, column=1, sticky='nsew', padx=(8, 16), pady=16)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        self.build_sidebar(side)
        self.build_main(main)

    def build_sidebar(self, side):
        head = ctk.CTkFrame(side, fg_color='transparent')
        head.grid(row=0, column=0, sticky='ew', pady=(0, 12))
        head.columnconfigure(0, weight=1)
        ctk.CTkLabel(head, text='Fourier Studio',
                     font=ctk.CTkFont(size=24, weight='bold')).grid(
            row=0, column=0, sticky='w')
        ctk.CTkLabel(head, text='Draw any image with rotating arrows',
                     text_color=MUTED).grid(row=1, column=0, sticky='w')
        self.theme_switch = ctk.CTkSwitch(
            head, text='Dark', width=60, progress_color=ACCENT,
            command=self.toggle_theme)
        self.theme_switch.select()
        self.theme_switch.grid(row=0, column=1, rowspan=2, sticky='e')

        # Image
        c = Card(side, 'Image')
        c.grid(row=1, column=0, sticky='ew', pady=(0, 12))
        self.file_label = ctk.CTkLabel(c, text='No file selected',
                                       text_color=MUTED, anchor='w')
        self.file_label.grid(row=1, column=0, sticky='ew', padx=16)
        row = ctk.CTkFrame(c, fg_color='transparent')
        row.grid(row=2, column=0, sticky='ew', padx=16, pady=(8, 16))
        row.columnconfigure(0, weight=1)
        ctk.CTkButton(row, text='Import image', command=self.open_file,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      corner_radius=10, height=36).grid(
            row=0, column=0, sticky='ew')
        ctk.CTkButton(row, text='Help', width=64, command=self.open_readme,
                      fg_color='transparent', border_width=1,
                      border_color=BORDER, text_color=('#222', '#ddd'),
                      hover_color=BORDER, corner_radius=10, height=36).grid(
            row=0, column=1, padx=(8, 0))

        # Colors
        c = Card(side, 'Colors')
        c.grid(row=2, column=0, sticky='ew', pady=(0, 12))
        self.bg_swatch = self.color_row(c, 1, 'Background', self.choose_bg,
                                        self.state.bg_hex)
        self.arrows_swatch = self.color_row(c, 2, 'Arrows', self.choose_arrow,
                                            self.state.arrows_hex)
        r = ctk.CTkFrame(c, fg_color='transparent')
        r.grid(row=3, column=0, sticky='ew', padx=16, pady=(6, 0))
        r.columnconfigure(0, weight=1)
        ctk.CTkLabel(r, text='Border colors').grid(row=0, column=0,
                                                   sticky='w')
        ctk.CTkButton(r, text='+ Add', width=60, height=28, corner_radius=8,
                      fg_color=ACCENT, hover_color=ACCENT_HOVER,
                      command=self.choose_border).grid(row=0, column=1)
        ctk.CTkButton(r, text='Clear', width=56, height=28, corner_radius=8,
                      fg_color='transparent', border_width=1,
                      border_color=BORDER, text_color=MUTED,
                      hover_color=BORDER, command=self.clear_borders).grid(
            row=0, column=2, padx=(6, 0))
        self.swatch_frame = ctk.CTkFrame(c, fg_color='transparent')
        self.swatch_frame.grid(row=4, column=0, sticky='ew', padx=16,
                               pady=(8, 16))
        self.refresh_swatches()

        # Parameters
        c = Card(side, 'Parameters')
        c.grid(row=3, column=0, sticky='ew', pady=(0, 12))
        self.var_order = tkinter.IntVar(value=DEFAULT_ORDER)
        self.var_fps = tkinter.IntVar(value=DEFAULT_FPS)
        self.var_duration = tkinter.IntVar(value=DEFAULT_DURATION)
        self.slider(c, 1, 'Order (arrows)', self.var_order, 1, 1000, '')
        self.slider(c, 2, 'Frames per second', self.var_fps, 1, 60, '')
        self.slider(c, 3, 'Duration', self.var_duration, 1, 120, ' s')
        ctk.CTkButton(c, text='Reset to defaults', height=28,
                      fg_color='transparent', text_color=MUTED,
                      hover_color=BORDER, command=self.reset_params).grid(
            row=4, column=0, sticky='e', padx=12, pady=(0, 10))

    def color_row(self, parent, r, text, command, color):
        row = ctk.CTkFrame(parent, fg_color='transparent')
        row.grid(row=r, column=0, sticky='ew', padx=16, pady=3)
        row.columnconfigure(0, weight=1)
        ctk.CTkLabel(row, text=text).grid(row=0, column=0, sticky='w')
        sw = ctk.CTkButton(row, text='', width=56, height=28,
                           corner_radius=8, fg_color=color, hover=False,
                           border_width=1, border_color=BORDER,
                           command=command)
        sw.grid(row=0, column=1)
        return sw

    def slider(self, parent, r, text, var, lo, hi, unit):
        box = ctk.CTkFrame(parent, fg_color='transparent')
        box.grid(row=r, column=0, sticky='ew', padx=16, pady=(2, 6))
        box.columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text=text).grid(row=0, column=0, sticky='w')
        val = ctk.CTkLabel(box, text=f'{var.get()}{unit}', text_color=ACCENT,
                           font=ctk.CTkFont(weight='bold'))
        val.grid(row=0, column=1, sticky='e')
        s = ctk.CTkSlider(
            box, from_=lo, to=hi, number_of_steps=hi - lo,
            variable=var, progress_color=ACCENT, button_color=ACCENT,
            button_hover_color=ACCENT_HOVER,
            command=lambda v: val.configure(text=f'{int(v)}{unit}'))
        s.grid(row=1, column=0, columnspan=2, sticky='ew', pady=(4, 0))
        var.trace_add('write', lambda *_: val.configure(
            text=f'{int(var.get())}{unit}'))

    def build_main(self, main):
        top = ctk.CTkFrame(main, fg_color=CARD, corner_radius=16,
                           border_width=1, border_color=BORDER)
        top.grid(row=0, column=0, sticky='ew', pady=(0, 12))
        top.columnconfigure(0, weight=1)
        self.status = ctk.CTkLabel(top, text='Import an image to start',
                                   text_color=MUTED, anchor='w')
        self.status.grid(row=0, column=0, sticky='ew', padx=16,
                         pady=(14, 4))
        self.progress = ctk.CTkProgressBar(top, progress_color=ACCENT,
                                           height=6)
        self.progress.set(0)
        self.progress.grid(row=1, column=0, sticky='ew', padx=16,
                           pady=(0, 14))
        self.run_button = ctk.CTkButton(
            top, text='Generate GIF', height=42, width=170, corner_radius=12,
            font=ctk.CTkFont(size=14, weight='bold'), fg_color=ACCENT,
            hover_color=ACCENT_HOVER, command=self.compute)
        self.run_button.grid(row=0, column=1, rowspan=2, padx=16, pady=14)

        stage = ctk.CTkFrame(main, fg_color='transparent')
        stage.grid(row=1, column=0, sticky='nsew')
        stage.columnconfigure((0, 1), weight=1, uniform='stage')
        stage.rowconfigure(0, weight=1)

        c1 = Card(stage, 'Original')
        c1.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        c1.rowconfigure(1, weight=1)
        self.img_label = ctk.CTkLabel(
            c1, text='Click “Import image”\nor click here', text_color=MUTED,
            cursor='hand2')
        self.img_label.grid(row=1, column=0, sticky='nsew', padx=16,
                            pady=(0, 16))
        self.img_label.bind('<Button-1>', lambda e: self.on_original_click())

        c2 = Card(stage, 'Animation')
        c2.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        c2.rowconfigure(1, weight=1)
        self.gif_label = ctk.CTkLabel(c2, text='Your GIF will appear here',
                                      text_color=MUTED)
        self.gif_label.grid(row=1, column=0, sticky='nsew', padx=16,
                            pady=(0, 16))

        ctk.CTkLabel(main, text='Project by Oscar Mejia', text_color=MUTED,
                     font=ctk.CTkFont(size=11)).grid(
            row=2, column=0, sticky='e', pady=(8, 0))

    # ---------------- helpers ----------------
    def toggle_theme(self):
        dark = bool(self.theme_switch.get())
        ctk.set_appearance_mode('dark' if dark else 'light')
        self.theme_switch.configure(text='Dark' if dark else 'Light')

    def set_status(self, text, color=None):
        self.status.configure(text=text, text_color=color or MUTED)

    def read_params(self):
        try:
            values = [int(v.get()) for v in
                      (self.var_order, self.var_fps, self.var_duration)]
        except (ValueError, tkinter.TclError):
            values = [0]
        if any(v <= 0 for v in values):
            MessageBox.showerror(
                title='Invalid parameters',
                message='Order, FPS and duration must be positive integers.')
            return None
        return tuple(values)

    def reset_params(self):
        self.var_order.set(DEFAULT_ORDER)
        self.var_fps.set(DEFAULT_FPS)
        self.var_duration.set(DEFAULT_DURATION)

    # ---------------- file / readme ----------------
    def open_readme(self):
        try:
            with open(README_PATH, 'r', encoding='utf-8',
                      errors='replace') as f:
                texto = f.read()
        except OSError:
            MessageBox.showerror(
                title='README', message='There is not a README file to show.')
            return
        win = ctk.CTkToplevel(self.root)
        win.title('Help')
        win.geometry('560x440')
        win.columnconfigure(0, weight=1)
        win.rowconfigure(0, weight=1)
        box = ctk.CTkTextbox(win, wrap='word', corner_radius=12)
        box.grid(row=0, column=0, sticky='nsew', padx=16, pady=16)
        box.insert('1.0', texto)
        box.configure(state='disabled')
        win.after(100, win.focus)

    def open_file(self):
        path = fd.askopenfilename(
            initialdir=ROOT_DIR, title='Select an image',
            filetypes=[('Images', '*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff'),
                       ('All files', '*.*')])
        if not path:
            return
        try:
            with Image.open(path) as img:
                thumb = img.convert('RGB')
                thumb.thumbnail(PREVIEW_SIZE)
        except Exception:
            MessageBox.showerror(title='Import',
                                 message='The selected file is not an image.')
            return
        self.state.filename = path
        self.preview_image = ctk.CTkImage(thumb, size=thumb.size)
        self.img_label.configure(image=self.preview_image, text='')
        self.file_label.configure(text=os.path.basename(path),
                                  text_color=('#111', '#eee'))
        self.set_status('Ready — press Generate GIF')

    def on_original_click(self):
        if self.state.filename:
            self.show_full_image()
        else:
            self.open_file()

    def show_full_image(self):
        try:
            with Image.open(self.state.filename) as img:
                full = img.convert('RGB')
        except Exception:
            MessageBox.showerror(title='Import',
                                 message='The file could not be opened.')
            return
        win = ctk.CTkToplevel(self.root)
        win.title(os.path.basename(self.state.filename))
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        full.thumbnail((int(sw * 0.8), int(sh * 0.8)))
        photo = ctk.CTkImage(full, size=full.size)
        lbl = ctk.CTkLabel(win, image=photo, text='')
        lbl.pack(padx=8, pady=8)
        win.after(100, win.focus)

    # ---------------- colors ----------------
    def pick(self, title, initial=None):
        _, hexv = colorchooser.askcolor(title=title, color=initial)
        return hexv

    def choose_bg(self):
        hexv = self.pick('Choose color for background', self.state.bg_hex)
        if hexv is None:
            return
        self.state.bg_rgb, self.state.bg_hex = hex_to_rgb(hexv), hexv
        self.bg_swatch.configure(fg_color=hexv)

    def choose_arrow(self):
        hexv = self.pick('Choose color for arrows', self.state.arrows_hex)
        if hexv is None:
            return
        self.state.arrows_rgb, self.state.arrows_hex = hex_to_rgb(hexv), hexv
        self.arrows_swatch.configure(fg_color=hexv)

    def choose_border(self):
        hexv = self.pick('Choose color for borders')
        if hexv is None:
            return
        self.state.border_colors.append(hexv)
        self.refresh_swatches()

    def clear_borders(self):
        self.state.border_colors.clear()
        self.refresh_swatches()

    def refresh_swatches(self):
        for w in self.swatch_frame.winfo_children():
            w.destroy()
        colors = self.state.border_colors
        if not colors:
            ctk.CTkLabel(self.swatch_frame, text_color=MUTED,
                         text='None — random colors are used').grid(
                row=0, column=0, sticky='w')
            return
        for i, c in enumerate(colors):
            ctk.CTkFrame(self.swatch_frame, width=26, height=26,
                         corner_radius=13, fg_color=c, border_width=1,
                         border_color=BORDER).grid(
                row=i // 8, column=i % 8, padx=2, pady=2)

    # ---------------- generation ----------------
    def compute(self):
        if self.worker is not None and self.worker.is_alive():
            return
        if not self.state.filename:
            self.set_status('Import an image first', DANGER)
            return
        params = self.read_params()
        if params is None:
            return
        orden, fps, duration = params
        s = self.state
        bc = [c / 255 for c in s.bg_rgb] if s.bg_rgb else [0, 0, 0]
        arrows = ([c / 255 for c in s.arrows_rgb]
                  if s.arrows_rgb else [1, 1, 1])
        fc = list(s.border_colors)
        filename = s.filename

        self.stop_animation()
        self.prepare_frames_dir()
        self.run_button.configure(state='disabled', text='Generating…')
        self.progress.set(0)
        self.set_status('Generating…', ACCENT)

        q = self.queue

        def progress(i, total):
            q.put(('progress', i, total))

        def work():
            try:
                n = generate_gif(filename, bc, fc, arrows, orden, fps,
                                 duration, progress=progress,
                                 out_dir=ROOT_DIR)
                q.put(('done', n, fps))
            except Exception as exc:
                q.put(('error', str(exc)))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    @staticmethod
    def prepare_frames_dir():
        os.makedirs(FRAMES_DIR, exist_ok=True)
        for p in glob.glob(os.path.join(FRAMES_DIR, '*.png')):
            try:
                os.remove(p)
            except OSError as e:
                print(f'Error: {e.strerror}')

    def poll_queue(self):
        try:
            while True:
                msg = self.queue.get_nowait()
                kind = msg[0]
                if kind == 'progress':
                    _, i, total = msg
                    self.progress.set(i / max(1, total))
                    self.set_status(f'Rendering frame {i} of {total}', ACCENT)
                elif kind == 'done':
                    _, n, fps = msg
                    self.run_button.configure(state='normal',
                                              text='Generate GIF')
                    self.progress.set(1)
                    self.set_status(f'Done — saved to {GIF_PATH}', SUCCESS)
                    self.play_gif(fps)
                elif kind == 'error':
                    self.run_button.configure(state='normal',
                                              text='Generate GIF')
                    self.set_status(f'Error: {msg[1]}', DANGER)
        except queue.Empty:
            pass
        self.root.after(100, self.poll_queue)

    # ---------------- gif playback ----------------
    def stop_animation(self):
        if self.anim_job is not None:
            self.root.after_cancel(self.anim_job)
            self.anim_job = None

    def play_gif(self, fps):
        self.stop_animation()
        try:
            with Image.open(GIF_PATH) as gif:
                self.gif_frames = []
                for fr in ImageSequence.Iterator(gif):
                    img = fr.convert('RGB')
                    img.thumbnail(GIF_SIZE)
                    self.gif_frames.append(img)
        except Exception:
            self.set_status('There is not a GIF to show', DANGER)
            return
        self.gif_images = {}
        self.gif_delay = max(1, 1000 // max(1, fps))
        self.show_frame(0)

    def show_frame(self, ind):
        if not self.gif_frames:
            return
        img = self.gif_images.get(ind)
        if img is None:
            fr = self.gif_frames[ind]
            img = ctk.CTkImage(fr, size=fr.size)
            self.gif_images[ind] = img
        self.gif_label.configure(image=img, text='')
        self.anim_job = self.root.after(
            self.gif_delay, self.show_frame, (ind + 1) % len(self.gif_frames))
