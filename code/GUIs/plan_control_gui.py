import os
import re
import tkinter as tk
from tkinter import ttk
from globals import *

from GUIs.utilities.utils import *

COLUMN_WIDTH_PADDING = 20
ROW_HEIGHT_PADDING = 10

BUTTON_WIDTH = 15
BUTTON_HEIGHT = 2

class Plan_Control_GUI(tk.Frame):
    def __init__(self, width, height, starting_angles, starting_pos, parent_root):
        super().__init__(parent_root) 

        # Screen Dimensions
        self.width = width
        self.height = height

        center_window(parent_root, self.width, self.height)

        self.config(width=self.width, height=self.height)
        self.pack_propagate(False)
        self.grid_propagate(False) 

        self.selected_button = "none"
        self.initialized = False
        self.no_pos_sliders = False
        self.playback_running = False

        # Panels
        self.save_panel = tk.Frame(self)
        self.bottom_panel = tk.Frame(self)

        self.save_panel.place(x=800, y=20)  # Adjust as needed
        self.bottom_panel.place(x=10, y=400)
        
        # Load servo sliders
        self.head_panel, self.left_arm_panel, self.right_arm_panel, self.left_leg_panel, self.right_leg_panel = create_servo_sliders(self)
        self.left_arm_pos_panel, self.right_arm_pos_panel, self.left_leg_pos_panel, self.right_leg_pos_panel = create_pos_sliders(self)

        self.load_buttons()
        self.new(starting_angles, starting_pos)

        self.mode = "Angles"
        self.position_number = 1
        self.initialized = True

    def load_buttons(self):
        # Bottom Panel Buttons
        #####################################
        mode_button = tk.Button(self.bottom_panel, text="Mode", bg="green", fg="white", font=("Arial", 14), width=BUTTON_WIDTH, height=BUTTON_HEIGHT, command=lambda: mode_button_click(self))
        mode_button.grid(row=0, column=0, padx=10, pady=10, sticky="w")

        # Run Custom Profile Button
        self.run_button = tk.Button(self.bottom_panel, text="Run Custom Profile", bg="green", fg="white", font=("Arial", 14), width=BUTTON_WIDTH, height=BUTTON_HEIGHT, command=self.run_custom_profile_button_click)
        self.run_button.grid(row=1, column=0, padx=10, pady=10, sticky="w")
        self.stop_button = tk.Button(
            self.bottom_panel, text="Stop Playback", bg="orange", fg="black",
            font=("Arial", 12), width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.stop_custom_profile_button_click, state="disabled"
        )
        self.stop_button.grid(row=2, column=0, padx=10, pady=10, sticky="w")
        exit_button = tk.Button(self.bottom_panel, text="Exit", bg="green", fg="white", font=("Arial", 14), width=BUTTON_WIDTH, height=BUTTON_HEIGHT, command=self.exit_button_click)
        exit_button.grid(row=3, column=0, padx=10, pady=10, sticky="w")

        # Single-line text box for selected profile
        self.selected_profile_entry = tk.Entry(self.bottom_panel, width=30)
        self.selected_profile_entry.grid(row=0, column=1, padx=10, pady=10, sticky="w")  # adjust as needed

        self.pattern_speed = tk.DoubleVar(value=1.0)
        tk.Label(self.bottom_panel, text="Overall move speed").grid(
            row=4, column=0, padx=10, pady=5, sticky="w"
        )
        self.pattern_speed_scale = ttk.Scale(
            self.bottom_panel,
            from_=0.25,
            to=2.0,
            orient="horizontal",
            variable=self.pattern_speed
        )
        self.pattern_speed_scale.grid(row=4, column=1, padx=10, pady=5, sticky="ew")
        self.pattern_speed_label = tk.Label(self.bottom_panel, text="1.0x")
        self.pattern_speed_label.grid(row=4, column=2, padx=5, pady=5)
        self.pattern_speed_scale.configure(
            command=lambda value: self.pattern_speed_label.config(
                text="{:.1f}x".format(float(value))
            )
        )

        # Small text box showing files in custom_profiles folder
        self.profile_list_box = tk.Text(self.bottom_panel, width=50, height=6)
        self.profile_list_box.grid(row=1, column=1, rowspan=3, padx=10, pady=10, sticky="w")  # adjust position as needed
        self.profile_list_box.config(state="normal")
        self.profile_list_box.bind("<Double-1>", self.on_profile_double_click)
        self.profile_list_box.bind("<Double-Button-1>", self.on_profile_double_click)
        self.profile_list_box.bind("<Button-1>", self.on_profile_double_click)

        self.load_profile_list()

        # Save Panel Buttons and Text Box
        #####################################
        self.save_scroll = tk.Scrollbar(self.save_panel)
        self.save_text = tk.Text(self.save_panel, width=80, height=20, yscrollcommand=self.save_scroll.set)
        self.save_scroll.config(command=self.save_text.yview)

        self.save_text.grid(row=0, column=0, padx=5, pady=5)
        self.save_text.bind("<ButtonRelease-1>", self.load_selected_position_timing)
        self.save_scroll.grid(row=0, column=0)

        self.status_bar = create_status_bar(self.save_panel, 5, 40, 10)
        self.status_bar.grid(row=1, column=0, sticky="nsew")
        
        # Save button
        self.save_button = tk.Button(self.save_panel, text="Save Position", bg="green", fg="white", font=("Arial", 12), width=20, command=self.save_current_position)
        self.save_button.grid(row=2, column=0, pady=10)

        self.pose_move_time = tk.StringVar(value="1.0")
        self.pose_hold_time = tk.StringVar(value="0.0")
        timing_panel = tk.LabelFrame(self.save_panel, text="New Position Timing")
        timing_panel.grid(row=3, column=0, padx=5, pady=(0, 10), sticky="w")
        tk.Label(timing_panel, text="Move (s)").pack(side="left", padx=(5, 2))
        tk.Spinbox(
            timing_panel, from_=0.0, to=30.0, increment=0.1,
            textvariable=self.pose_move_time, width=6
        ).pack(side="left", padx=(0, 10))
        tk.Label(timing_panel, text="Hold (s)").pack(side="left", padx=(0, 2))
        tk.Spinbox(
            timing_panel, from_=0.0, to=60.0, increment=0.1,
            textvariable=self.pose_hold_time, width=6
        ).pack(side="left", padx=(0, 10))

        self.file_name_entry = tk.Entry(self.save_panel, width=30)
        self.file_name_entry.grid(row=4, column=0, pady=10)   # adjust as needed

        self.save_file_button = tk.Button(self.save_panel, text="Save to File", bg="green", fg="white", font=("Arial", 12), width=20, command=self.save_to_file)
        self.save_file_button.grid(row=5, column=0, pady=10)

        self.clear_saved_positions_button = tk.Button(self.save_panel, text="Clear Saved Positions", bg="green", fg="white", font=("Arial", 12), width=20, command=self.clear_saved_positions)
        self.clear_saved_positions_button.grid(row=6, column=0, pady=10)
      
    def new(self, angles, pos):
        self.head_panel.set_all([90,90])
        self.left_arm_panel.set_all([90,90,90])
        self.right_arm_panel.set_all([90,90,90])
        self.left_leg_panel.set_all(angles[0:6])
        self.right_leg_panel.set_all(angles[6:12])
        #self.left_arm_pos_panel.set_all(pos[0:3])
        #self.right_arm_pos_panel.set_all(pos[0:3])
        self.left_leg_pos_panel.set_all(pos[0:3])
        self.right_leg_pos_panel.set_all(pos[0:3])

    def gui_update(self):
        self.update_idletasks()
        self.update()

        self.load_profile_list()

        if self.mode != getattr(self, "last_mode", None):
            if self.mode == "Kinematics":
                hide_angle_sliders(self)
                show_kinematic_sliders(self)
            elif self.mode == "Angles":
                hide_kinematic_sliders(self)
                show_angle_sliders(self)
            self.last_mode = self.mode

        button_actions = {
            "run_custom_profile": (True, "run_custom_profile"),
            "stop_custom_profile": (True, "stop_custom_profile"),
            "exit": (False, self.selected_button)
        }

        result = button_actions.get(self.selected_button, (True, "none"))
        self.selected_button = "none" # Reset after handling
        return result
   
    def save_current_position(self):
        angles = get_all_slider_angles(self)
        try:
            move_time = float(self.pose_move_time.get())
            hold_time = float(self.pose_hold_time.get())
            if not 0 <= move_time <= 30 or not 0 <= hold_time <= 60:
                raise ValueError
        except ValueError:
            self.status_bar.print("Move time must be 0-30 seconds; hold time must be 0-60 seconds.")
            return

        line = "Position{}: {} | Move: {:.1f} | Hold: {:.1f}\n".format(
            self.position_number, angles, move_time, hold_time
        )
        self.position_number += 1
        if self.position_number == 2 and not self.save_text.get("1.0", tk.END).strip():
            self.save_text.insert(tk.END, "# HUMANOID_PROFILE_V2\n")
        self.save_text.insert(tk.END, line)
        self.save_text.see(tk.END)

    def _selected_saved_position_line(self):
        line_start = self.save_text.index("insert linestart")
        line_end = self.save_text.index("insert lineend")
        line = self.save_text.get(line_start, line_end).strip()
        if not re.match(r"^Position\d+\s*:", line):
            return None, None, None
        return line_start, line_end, line

    def load_selected_position_timing(self, event=None):
        _, _, line = self._selected_saved_position_line()
        if not line:
            return

        move_match = re.search(r"\bMove\s*:\s*([0-9]*\.?[0-9]+)", line)
        hold_match = re.search(r"\bHold\s*:\s*([0-9]*\.?[0-9]+)", line)
        self.pose_move_time.set(move_match.group(1) if move_match else "1.5")
        self.pose_hold_time.set(hold_match.group(1) if hold_match else "0.0")

    def load_profile_list(self):
        folder = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "utilities",
            "custom_profiles"
        )

        # Clear box
        self.profile_list_box.delete("1.0", tk.END)

        # Ensure folder exists
        if not os.path.exists(folder):
            self.profile_list_box.insert(tk.END, "Profile folder not found.\n")
            return

        files = os.listdir(folder)

        if not files:
            self.profile_list_box.insert(tk.END, f"No profiles found at {folder}.\n")
            return

        self.profile_list_box.insert(tk.END, "Profiles found at utilities\\custom_profiles.\n")
        # List files
        for f in files:
            self.profile_list_box.insert(tk.END, f + "\n")

    def on_profile_double_click(self, event):
        print("Clicked line:")

        # Get the index of the clicked position
        index = self.profile_list_box.index(f"@{event.x},{event.y}")

        # Get the full line number
        line_number = index.split(".")[0]

        # Extract the entire line
        line = self.profile_list_box.get(f"{line_number}.0", f"{line_number}.end").strip()

        # Ignore empty or header lines
        if not line or "Profiles found" in line:
            return

        # Put filename into the entry box
        self.selected_profile_entry.delete(0, tk.END)
        self.selected_profile_entry.insert(0, line)


    def save_to_file(self):
        # Get filename from entry box
        filename = self.file_name_entry.get().strip()

        if not filename:
            print("No filename entered.")
            return

        # Ensure .ini extension
        if not filename.endswith(".ini"):
            filename += "_" + str(ID) + ".ini"

        # Build full path to custom_profiles folder
        folder = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "utilities",
            "custom_profiles"
        )

        # Ensure folder exists
        if not os.path.exists(folder):
            os.makedirs(folder)

        full_path = os.path.join(folder, filename)

        # Get all saved positions from the text box
        content = self.save_text.get("1.0", tk.END).strip()

        # Write to file
        with open(full_path, "w") as f:
            f.write(content)

        print(f"Saved profile to: {full_path}")

    def clear_saved_positions(self):
        self.save_text.delete("1.0", tk.END)
        self.position_number = 1  

    def get_selected_profile_path(self):
        # Get raw filename from the text box
        filename = self.selected_profile_entry.get().strip()

        if not filename:
            self.status_bar.print("No profile selected.")
            return None
        return filename

    def get_pattern_speed(self):
        return float(self.pattern_speed.get())

    def get_movement_click(self, movement): self.selected_button = movement
    def get_mode(self): return self.mode
    def stand_button_click(self): self.selected_button = "stand"
    def run_custom_profile_button_click(self): self.selected_button = "run_custom_profile"
    def stop_custom_profile_button_click(self): self.selected_button = "stop_custom_profile"

    def set_playback_running(self, running):
        self.playback_running = running
        self.run_button.config(state="disabled" if running else "normal")
        self.stop_button.config(state="normal" if running else "disabled")
    #def save_to_file(self): self.selected_button = "save_to_file"
    def exit_button_click(self): self.selected_button = "exit"; self.close()
    def close(self): self.destroy()
    
   
