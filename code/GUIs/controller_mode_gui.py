import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import pygame as pg
import time
from globals import *

from GUIs.utilities.utils import *

COLUMN_WIDTH_PADDING = 10
ROW_HEIGHT_PADDING = 3
BETWEEN_FRAME_XPADDING = 10
BETWEEN_FRAME_YPADDING = 2

BUTTON_WIDTH = 15
BUTTON_HEIGHT = 2

BUTTON_NAMES = {
    0: (True, "A"),
    1: (True, "B"),
    2: (True, "X"),
    3: (True, "Y"),
    4: (True, "LB"),
    5: (True, "RB") ,
    6: (True, "camera"),
    7: (True, "accel"),
    8: (True, "Xbox"),
}

class Controller_Mode_GUI(tk.Frame):
    def __init__(self, width, height, parent_root):
        super().__init__(parent_root) 

        self.width = width
        self.height = height

        self.config(width=self.width, height=self.height)
        self.pack_propagate(False)

        self.initialized = False
        self.no_pos_sliders = True
        
        self.exit_application = False
        self.selected_button = "none"
        self.last_button = "none"
        self.key_pressed = None
        self.shift_forward = 0.0
        self.shift_weight = 0.0
        self.shift_height = WALKING_HEIGHT
        self.last_shift_values = [0.0, 0.0, WALKING_HEIGHT]
        self.left_trigger = 0.0
        self.right_trigger = 0.0
        self.shift_deadzone = 0.15
        self.height_shift_rate = 5.0
        self.last_input_update = time.monotonic()

        self.canvas = tk.Canvas(self, width=500, height=400)
        self.canvas.pack(anchor=tk.NW)

        self.right_bottom_panel = tk.Frame(self)
        self.right_bottom_panel.place(x=0, y=410, width=500, height=280)

        self.load_widgets()
        self.status_bar = create_status_bar(self.right_bottom_panel, 20, 40, 10)
        self.status_bar.pack(fill="both", expand=True)

        self.xbox_img = self.load_image(400, 300, "assets/xbox_controller.png")
        
        #self.place_image(50, 50)
        self.draw_image(0, 0)
        self.create_controls_legend()

        self.idx = 0

        # --- Initialize pygame for controller input ---
        pg.init()
        pg.joystick.init()

        self.controllers = {}
        self.rescan_controllers()

        self.mode = "Kinematics"
        self.initialized = True

    def create_controls_legend(self):
        panel = tk.LabelFrame(self, text="Controller Controls", padx=10, pady=8)
        panel.place(x=520, y=20, width=420, height=330)

        controls = [
            ("D-pad up / down", "Walk forward / backward"),
            ("D-pad left / right", "Turn left / right"),
            ("Right stick left / right", "Shift weight left / right"),
            ("Right stick up / down", "Shift weight forward / backward"),
            ("Left trigger", "Lower the robot"),
            ("Right trigger", "Raise the robot"),
            ("Back / View", "Toggle the camera"),
            ("Start / Menu", "Run the accelerometer test"),
            ("A / B / X / Y / bumpers", "No action assigned in this mode"),
        ]

        for row, (control, action) in enumerate(controls):
            tk.Label(
                panel,
                text=control,
                font=("Arial", 10, "bold"),
                anchor="w",
            ).grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=3)
            tk.Label(
                panel,
                text=action,
                font=("Arial", 10),
                anchor="w",
                justify="left",
                wraplength=205,
            ).grid(row=row, column=1, sticky="nw", pady=3)

        tk.Label(
            panel,
            text="Controller button numbering can vary by device. Test in simulation first.",
            font=("Arial", 9),
            justify="left",
            wraplength=380,
        ).grid(row=len(controls), column=0, columnspan=2, sticky="w", pady=(8, 0))

    def rescan_controllers(self):
        """Rescan and update controller list."""
        connected = pg.joystick.get_count()

        # Add new controllers
        for i in range(connected):
            if i not in self.controllers:
                joy = pg.joystick.Joystick(i)
                joy.init()
                self.controllers[i] = joy
                print(f"Connected: {joy.get_name()} (ID {i})")

        # Remove controllers that disappeared
        to_remove = []
        for i in self.controllers:
            if i >= connected:
                to_remove.append(i)

        for i in to_remove:
            print(f"Disconnected: ID {i}")
            del self.controllers[i]

    def draw_button_press(self, button):
        r = 10

        # Remove previous highlight
        if self.idx > 50000:
            self.canvas.delete("btn")
            self.idx = 0
            print("Cleared highlights")

        if button == 0:   # A
            x, y = 300, 115
            color = "green"
        elif button == 1: # B
            x, y = 325, 92
            color = "red"
        elif button == 2: # X
            x, y = 275, 90
            color = "blue"
        elif button == 3: # Y
            x, y = 300, 65
            color = "yellow"
        elif button == 4: # LB
            x, y = 100, 25
            color = "purple"
        elif button == 5: # RB
            x, y = 300, 25
            color = "orange"
        elif button == 6: # Back
            x, y = 175, 90
            color = "gray"
        elif button == 7: # Start
            x, y = 225, 90
            color = "gray"
        elif button == 8: # Xbox
            x, y = 200, 90
            color = "green"
        else:
            x, y = -100, -100  # Off-screen for unmapped buttons
            color = "black"
            self.idx += 1

        # Draw the new highlight
        self.canvas.create_oval(
            x-r, y-r, x+r, y+r,
            fill=color,
            outline="",
            tag="btn"
        )

    def draw_image(self, x, y):
        #self.canvas = tk.Canvas(self, width=self.xbox_img.width()+50, height=self.xbox_img.height()+50)
        #self.canvas.pack(anchor=tk.NW)
        self.canvas.create_image(x, y, anchor=tk.NW, image=self.xbox_img)   
        
    def load_image(self, img_width, img_height, path):
        # Load and resize the image
        image = Image.open(path)
        image = image.resize((img_width, img_height), Image.ANTIALIAS)
        
        return ImageTk.PhotoImage(image)
    
    def load_widgets(self):
        self.create_all_buttons()

    def create_all_buttons(self):
        buttons = {
            "Exit":  (520, 370, "green", self.exit_button_click)
        }
        for text, (x, y, color, cmd) in buttons.items():
            self.create_button(text, x, y, color, cmd)

    def create_button(self, text, x, y, color, command, width=BUTTON_WIDTH, height=BUTTON_HEIGHT):
        button = tk.Button(self, text=text, bg=color, fg="white", font=("Arial", 14),
                         width=width, height=height, command=command)
    
        button.place(x=x, y=y)
        return button
    
    def get_controller_action(self):
        # Returns the last button pressed this frame
        button = self.events()
        result = BUTTON_NAMES.get(button, (True, "none"))
        return result[1]   # return the action string

    def gui_update(self):
        if self.exit_application:
            return False, self.selected_button
        else:
            self.update_idletasks()
            self.update()
            
            if self.exit_application:
                return False, self.selected_button

            # Process controller buttons, D-pad, and analog controls.
            self.button = self.events()
            if isinstance(self.button, int):
                self.draw_button_press(self.button)
                result = BUTTON_NAMES.get(self.button, (True, "none"))
            elif self.button:
                result = (True, self.button)
            else:
                result = (True, "none")

            now = time.monotonic()
            elapsed = min(now - self.last_input_update, 0.1)
            self.last_input_update = now
            trigger_delta = self.right_trigger - self.left_trigger
            self.shift_height = max(
                SHIFT_HEIGTH_MIN,
                min(
                    SHIFT_HEIGTH_MAX,
                    self.shift_height + trigger_delta * self.height_shift_rate * elapsed
                )
            )
            
            # Resets 
            self.selected_button = "none" # Reset after handling
            self.rescan_controllers()

            return result
        
    def events(self):
        action = None
        for event in pg.event.get():
            if event.type == pg.QUIT:
                self.quit()

            # Get button press, Joysticks handled in update loop
            if event.type == pg.KEYDOWN:
                self.key_pressed = event.key
                print(f"Key pressed: {self.key_pressed}")

            if event.type == pg.JOYBUTTONDOWN:
                self.controller_number = event.joy  
                action = event.button
                print(f"Controller {self.controller_number} button pressed: {event.button}")
            elif event.type == pg.JOYHATMOTION:
                hat_x, hat_y = event.value
                if hat_y > 0:
                    action = "walk_forward"
                elif hat_y < 0:
                    action = "walk_backward"
                elif hat_x < 0:
                    action = "turn_left"
                elif hat_x > 0:
                    action = "turn_right"
            elif event.type == pg.JOYAXISMOTION:
                joystick = self.controllers.get(event.joy)
                if joystick is None:
                    continue
                if event.axis == 2:
                    value = event.value
                    if abs(value) < self.shift_deadzone:
                        value = 0.0
                    self.shift_weight = value * max(
                        abs(SHIFT_WEIGTH_MIN), abs(SHIFT_WEIGTH_MAX)
                    )
                elif event.axis == 3:
                    value = event.value
                    if abs(value) < self.shift_deadzone:
                        value = 0.0
                    self.shift_forward = -value * max(
                        abs(SHIFT_FORWARD_MIN), abs(SHIFT_FORWARD_MAX)
                    )
                elif event.axis == 4:
                    self.left_trigger = max(0.0, min(1.0, (event.value + 1.0) / 2.0))
                elif event.axis == 5:
                    self.right_trigger = max(0.0, min(1.0, (event.value + 1.0) / 2.0))

        return action

    def get_shift_values(self):
        return self.shift_forward, self.shift_weight, self.shift_height

    def reset_shift_values(self, values):
        self.shift_forward, self.shift_weight, self.shift_height = values
        self.last_shift_values = list(values)
    
    def close(self):
        self.destroy()
        self.exit_application = True
        print("close")

    def exit_button_click(self): self.selected_button = "exit"; self.close()
    def get_mode(self): return self.mode
