import os
import cv2
import numpy as np
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

from GUIs.utilities.utils import *

class HSV_Tuner_GUI(tk.Frame):
    def __init__(self, width, height, parent_root):
        super().__init__(parent_root)
        
        self.width = width
        self.height = height

        center_window(parent_root, self.width, self.height)
        parent_root.geometry(f"{self.width}x{self.height}")

        parent_root.resizable(True, False)   # width resizable, height fixed
        #self.config(width=self.width//2, height=self.height)

        self.pack_propagate(False)

        # Internal state
        self.camera_active = False
        self.cap = None
        self.image = None
        self.tk_image = None

        self.selected_button = "none"
        self.initialized = False

        self.left_panel = tk.Frame(self)
        self.right_panel = tk.Frame(self)
        self.bottom_panel = tk.Frame(self)

        self.left_panel.place(x=0, y=0, width=self.width//2, height=self.height//2)
        self.right_panel.place(x=self.width//2, y=0, width=self.width//2, height=self.height//2)
        self.bottom_panel.place(x=0, y=self.height//2, width=self.width, height=self.height//2)

        self.status_bar = create_status_bar(self.bottom_panel, 40, 20, 10)
        self.status_bar.place(x=20, y=20)

        self.wall_hsv = []
        self.ball_hsv = []

        self.load()
        self.load_sliders()

        self.load_selected_source()

    def load(self):
        # Base directory of this script
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
  
    def load_sliders(self):
        # Dropdown
        img_dir = os.path.join(self.base_dir, "assets")
        print("Image Directory " + str(img_dir))

        self.image_paths = {
            "Blue Ball": os.path.join(img_dir, "blue_ball_picture.png"),
            "Green Ball": os.path.join(img_dir, "green_ball_picture.png")
        }

        options = list(self.image_paths.keys()) + ["Live Camera Feed"]

        self.canvas = tk.Canvas(self, width=600, height=450, bg="black")
        self.canvas.place(x=700, y=70)

        self.combo = ttk.Combobox(self, values=options, state="readonly")
        self.combo.set("Blue Ball")
        self.combo.place(x=20, y=20, width=300, height=30)
        self.combo.bind("<<ComboboxSelected>>", self.load_selected_source)

        wall_lbl = tk.Label(self.left_panel, text="Wall HSV")
        starting_x = 60
        wall_lbl.place(x=20, y=starting_x)

        # LEFT PANEL SLIDERS
        self.wall_h_min = tk.Scale(self.left_panel, from_=0, to=179, orient="horizontal",
                            label="H Min", command=self.on_slider_change)
        self.wall_s_min = tk.Scale(self.left_panel, from_=0, to=255, orient="horizontal",
                            label="S Min", command=self.on_slider_change)
        self.wall_v_min = tk.Scale(self.left_panel, from_=0, to=255, orient="horizontal",
                            label="V Min", command=self.on_slider_change)

        self.wall_h_min.place(x=20, y=20+starting_x, width=100)
        self.wall_s_min.place(x=20, y=90+starting_x, width=100)
        self.wall_v_min.place(x=20, y=160+starting_x, width=100)

        # RIGHT PANEL SLIDERS
        self.wall_h_max = tk.Scale(self.left_panel, from_=0, to=179, orient="horizontal",
                            label="H Max", command=self.on_slider_change)
        self.wall_s_max = tk.Scale(self.left_panel, from_=0, to=255, orient="horizontal",
                            label="S Max", command=self.on_slider_change)
        self.wall_v_max = tk.Scale(self.left_panel, from_=0, to=255, orient="horizontal",
                            label="V Max", command=self.on_slider_change)

        self.wall_h_max.place(x=20+100, y=20+starting_x, width=100)
        self.wall_s_max.place(x=20+100, y=90+starting_x, width=100)
        self.wall_v_max.place(x=20+100, y=160+starting_x, width=100)

        ball_lbl = tk.Label(self.right_panel, text="Ball HSV")
        ball_lbl.place(x=20, y=starting_x)

        # LEFT PANEL SLIDERS
        self.ball_h_min = tk.Scale(self.right_panel, from_=0, to=179, orient="horizontal",
                            label="H Min", command=self.on_slider_change)
        self.ball_s_min = tk.Scale(self.right_panel, from_=0, to=255, orient="horizontal",
                            label="S Min", command=self.on_slider_change)
        self.ball_v_min = tk.Scale(self.right_panel, from_=0, to=255, orient="horizontal",
                            label="V Min", command=self.on_slider_change)

        self.ball_h_min.place(x=20, y=20+starting_x, width=100)
        self.ball_s_min.place(x=20, y=90+starting_x, width=100)
        self.ball_v_min.place(x=20, y=160+starting_x, width=100)

        # RIGHT PANEL SLIDERS
        self.ball_h_max = tk.Scale(self.right_panel, from_=0, to=179, orient="horizontal",
                            label="H Max", command=self.on_slider_change)
        self.ball_s_max = tk.Scale(self.right_panel, from_=0, to=255, orient="horizontal",
                            label="S Max", command=self.on_slider_change)
        self.ball_v_max = tk.Scale(self.right_panel, from_=0, to=255, orient="horizontal",
                            label="V Max", command=self.on_slider_change)

        self.ball_h_max.place(x=20+100, y=20+starting_x, width=100)
        self.ball_s_max.place(x=20+100, y=90+starting_x, width=100)
        self.ball_v_max.place(x=20+100, y=160+starting_x, width=100)

        # DEFAULTS
        self.ball_h_max.set(179)
        self.ball_s_max.set(255)
        self.ball_v_max.set(255)

        self.wall_h_max.set(179)
        self.wall_s_max.set(255)
        self.wall_v_max.set(255)

        # BUTTONS
        save_btn = tk.Button(self.left_panel, text="Save HSV", command=self.save_hsv_values)
        save_btn.place(x=20, y=240+starting_x, width=200, height=40)

        exit_btn = tk.Button(self.right_panel, text="Exit", command=self.exit)
        exit_btn.place(x=20, y=240+starting_x, width=200, height=40)

    def on_slider_change(self, value):
        print(f"Slider value {value}")

    def gui_update(self):
        self.update_idletasks()
        self.update()
        self.update_image()

        button_actions = {
            "save": (True, "save"),
            "exit": (False, self.selected_button)
        }

        result = button_actions.get(self.selected_button, (True, "none"))
        self.selected_button = "none" # Reset after handling
        return result

    def get_wall_hsv_values(self):
        self.wall_hsv = [self.wall_h_min.get(), self.wall_s_min.get(), self.wall_v_min.get(), self.wall_h_max.get(), self.wall_s_max.get(), self.wall_v_max.get()]
        return self.wall_hsv
    
    def get_ball_hsv_values(self):
        self.ball_hsv = [self.ball_h_min.get(), self.ball_s_min.get(), self.ball_v_min.get(), self.ball_h_max.get(), self.ball_s_max.get(), self.ball_v_max.get()]
        return self.ball_hsv

    def load_selected_source(self, *args):
        selection = self.combo.get()

        # Stop camera if switching away
        if self.camera_active:
            self.camera_active = False
            if self.cap is not None:
                self.cap.release()

        if selection == "Live Camera Feed":
            self.cap = cv2.VideoCapture(0)
            self.camera_active = True
            self.update_camera()
            return

        # Load static image
        self.image = cv2.imread(self.image_paths[selection])

    def update_image(self, *args):
        if self.image is None:
            return

        lower = np.array([0, 0, 0])
        upper = np.array([255, 255, 255])
        hsv = cv2.cvtColor(self.image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower, upper)
        result = cv2.bitwise_and(self.image, self.image, mask=mask)

        rgb = cv2.cvtColor(result, cv2.COLOR_BGR2RGB)
        rgb = cv2.resize(rgb, (int(600/2), int(450/2)))
        self.tk_image = ImageTk.PhotoImage(Image.fromarray(rgb))

        self.canvas.create_image(0, 0, anchor="nw", image=self.tk_image)

        wall_lower = np.array([self.wall_h_min.get(), self.wall_s_min.get(), self.wall_v_min.get()])
        wall_upper = np.array([self.wall_h_max.get(), self.wall_s_max.get(), self.wall_v_max.get()])

        wall_hsv = cv2.cvtColor(self.image, cv2.COLOR_BGR2HSV)
        wall_mask = cv2.inRange(wall_hsv, wall_lower, wall_upper)
        wall_result = cv2.bitwise_and(self.image, self.image, mask=wall_mask)

        wall_rgb = cv2.cvtColor(wall_result, cv2.COLOR_BGR2RGB)
        wall_rgb = cv2.resize(wall_rgb, (int(600/2), int(450/2)))
        self.wall_tk_image = ImageTk.PhotoImage(Image.fromarray(wall_rgb))

        self.canvas.create_image(int(600/2), 0, anchor="nw", image=self.wall_tk_image)

        ball_lower = np.array([self.ball_h_min.get(), self.ball_s_min.get(), self.ball_v_min.get()])
        ball_upper = np.array([self.ball_h_max.get(), self.ball_s_max.get(), self.ball_v_max.get()])

        ball_hsv = cv2.cvtColor(self.image, cv2.COLOR_BGR2HSV)
        ball_mask = cv2.inRange(ball_hsv, ball_lower, ball_upper)
        ball_result = cv2.bitwise_and(self.image, self.image, mask=ball_mask)

        ball_rgb = cv2.cvtColor(ball_result, cv2.COLOR_BGR2RGB)
        ball_rgb = cv2.resize(ball_rgb, (int(600/2), int(450/2)))
        self.ball_tk_image = ImageTk.PhotoImage(Image.fromarray(ball_rgb))

        self.canvas.create_image(int(600/2), int(450/2), anchor="nw", image=self.ball_tk_image)
    
    def get_mode(self): return "None"
    def save_hsv_values(self): self.selected_button = "save"
    def exit(self): self.selected_button = "exit"; self.close()
    def close(self): self.destroy()

    