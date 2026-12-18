import tkinter as tk
from tkinter import ttk
from GUIs.utilities.utils import *

BUTTON_WIDTH = 15
BUTTON_HEIGHT = 2
BUTTON_YPADDING = 5

class Startup_GUI(tk.Frame):
    def __init__(self, width, height, hostname, username, location, com_port, baudrate, parent_root):
        super().__init__(parent_root)

        self.width = width
        self.height = height
        self.config(width=self.width, height=self.height)
        self.pack_propagate(False)

        # Stored values
        self.hostname = hostname
        self.username = username
        self.location = location
        self.com_port = com_port
        self.baudrate = baudrate

        # State
        self.exit_application = False
        self.selected_button = "none"
        self.robot_servo_connection = False
        self.robot_camera_connection = False

        # Layout columns
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.columnconfigure(2, weight=1)

        self.load_widgets()

    # ----------------------------------------------------------
    # BUILD LAYOUT
    # ----------------------------------------------------------
    def load_widgets(self):

        left = tk.Frame(self)
        left.grid(row=0, column=0, rowspan=2, sticky="n", padx=10, pady=5)

        center = tk.Frame(self)
        center.grid(row=0, column=1, sticky="n", padx=10, pady=5)

        right = tk.Frame(self)
        right.grid(row=0, column=2, sticky="n", padx=10, pady=5)

        bottom = tk.Frame(self)
        bottom.grid(row=1, column=1, columnspan=2, sticky="nsew", padx=10, pady=5)

        left.grid_propagate(False)
        center.grid_propagate(False)
        right.grid_propagate(False)
        bottom.grid_propagate(False)

        left.config(width=500, height=self.height-50)
        center.config(width=500, height=470)
        right.config(width=400, height=470)
        bottom.config(width=900, height=210)

        self.create_pi_selector(left)
        self.create_ssh_section(left)
        self.create_command_reference(left)
        self.create_command_entry(left)

        self.create_firmware_buttons(center)

        self.create_simulate_scale(right)
        #self.create_recal_scale(right)
        #self.create_nrf_buttons(right)
        self.create_mode_buttons(right)
        self.create_firmware_crc_box(left)
        tk.Label(bottom, text="Status Output").grid(
            row=0, column=0, pady=(0, 4), sticky="w"
        )
        self.status_bar = create_status_bar(bottom, 9, 100, 9)
        self.status_bar.grid(row=1, column=0, sticky="nsew")
        bottom.grid_rowconfigure(1, weight=1)
        bottom.grid_columnconfigure(0, weight=1)

    # ----------------------------------------------------------
    # LEFT COLUMN
    # ----------------------------------------------------------
    def create_pi_selector(self, parent):
        tk.Label(parent, text="Select Pi").grid(row=0, column=0, pady=(0,5))
        self.pi_selector_scale = ttk.Scale(parent, from_=0, to=1, orient="horizontal")
        self.pi_selector_scale.grid(row=1, column=0, pady=5)
        tk.Label(parent, text="Pi 3        Pi Zero").grid(row=2, column=0)
        self.pi_selector_scale.set(1)

    def create_ssh_section(self, parent):
        self.ip_label = tk.Label(parent, text=f"IP Addr: {self.hostname}")
        self.ip_label.grid(row=3, column=0, pady=(20,0))

        self.username_label = tk.Label(parent, text=f"Username: {self.username}")
        self.username_label.grid(row=4, column=0)

        ssh_status_frame = tk.Frame(parent)
        ssh_status_frame.grid(row=5, column=0, pady=5, sticky="w")

        self.ssh_button = tk.Button(
            ssh_status_frame, text="Servo SSH", bg="blue", fg="white", font=("Arial", 12),
            width=14, height=2,
            command=self.ssh_servo_button_click
        )
        self.ssh_button.grid(row=0, column=0, padx=2, pady=2)

        self.ssh_camera_button = tk.Button(
            ssh_status_frame, text="Camera SSH", bg="blue", fg="white", font=("Arial", 12),
            width=14, height=2,
            command=self.ssh_camera_button_click
        )
        self.ssh_camera_button.grid(row=1, column=0, padx=2, pady=2)

        self.ssh_both_button = tk.Button(
            ssh_status_frame, text="Both SSH", bg="blue", fg="white", font=("Arial", 12),
            width=14, height=2,
            command=self.ssh_both_button_click
        )
        self.ssh_both_button.grid(row=2, column=0, padx=2, pady=(5, 2))
        
        self.ssh_pi_camera_indicator = tk.Button(
            ssh_status_frame, text="Camera: No", bg="red", fg="white",
            font=("Arial", 9), width=10, height=1
        )
        self.ssh_pi_camera_indicator.grid(row=1, column=1, padx=8, pady=1)

        self.ssh_pi_servo_indicator = tk.Button(
            ssh_status_frame, text="Servo: No", bg="red", fg="white",
            font=("Arial", 9), width=10, height=1
        )
        self.ssh_pi_servo_indicator.grid(row=0, column=1, padx=8, pady=1)

    def create_firmware_crc_box(self, parent):
        frame = tk.LabelFrame(parent, text="Firmware CRC32")
        frame.grid(row=6, column=0, padx=2, pady=(8, 0), sticky="w")

        tk.Label(frame, text="Pi").grid(row=0, column=0, padx=4, sticky="w")
        tk.Label(frame, text="Local").grid(row=0, column=1, padx=4)
        tk.Label(frame, text="Remote").grid(row=0, column=2, padx=4)
        tk.Label(frame, text="Status").grid(row=0, column=3, padx=4)

        self.firmware_crc_labels = {}
        for row, target in enumerate(("servo", "camera"), start=1):
            tk.Label(frame, text=target.title()).grid(
                row=row, column=0, padx=4, sticky="w"
            )
            local_label = tk.Label(frame, text="--------", width=10)
            local_label.grid(row=row, column=1, padx=4)
            remote_label = tk.Label(frame, text="--------", width=10)
            remote_label.grid(row=row, column=2, padx=4)
            status_label = tk.Label(frame, text="Not checked", width=12)
            status_label.grid(row=row, column=3, padx=4)
            self.firmware_crc_labels[target] = (
                local_label, remote_label, status_label
            )

    def update_firmware_crc(self, target, local_crc=None, remote_crc=None, error=None):
        local_label, remote_label, status_label = self.firmware_crc_labels[target]
        local_label.config(text=local_crc or "--------")
        remote_label.config(text=remote_crc or "--------")

        if error:
            status_label.config(text="Error", fg="red")
        elif local_crc and remote_crc:
            matches = local_crc.upper() == remote_crc.upper()
            status_label.config(
                text="Match" if matches else "Install needed",
                fg="green" if matches else "red"
            )
        else:
            status_label.config(text="Not checked", fg="black")

    # ----------------------------------------------------------
    # CENTER COLUMN
    # ----------------------------------------------------------
    def create_firmware_buttons(self, parent):
        self.file_path_label = tk.Label(
            parent,
            text=f"File Location: {self.location}",
            wraplength=480,
            justify="left"
        )
        self.file_path_label.grid(row=0, column=0, columnspan=2, pady=(0,10), sticky="w")

        buttons = [
            ("Install Firmware", self.firmware_button_click),
            ("Uninstall Firmware", self.uninstall_firmware_button_click),
            ("Test Accelerometer", self.test_accelerometer_button_click),
            ("Test Camera", self.test_camera_button_click),
            ("Run Raspi Config", self.run_raspi_config_button_click),
            ("Reboot Pi", self.run_reboot_button_click),
        ]

        for i, (text, cmd) in enumerate(buttons):
            row = 1 + i // 2
            if row >= 3:
                row += 1
            column = i % 2
            tk.Button(
                parent, text=text, bg="blue", fg="white", font=("Arial", 12),
                width=14, height=BUTTON_HEIGHT,
                command=cmd
            ).grid(row=row, column=column, padx=4, pady=5, sticky="ew")
            parent.grid_columnconfigure(column, weight=1)
        parent.grid_rowconfigure(3, minsize=24)

    def create_command_entry(self, parent):
        tk.Label(parent, text="Command Line Argument").grid(
            row=12, column=0, pady=(8, 3), sticky="w"
        )

        self.cmd_line_arg = tk.StringVar()
        self.cmd_line_entry = tk.Entry(parent, textvariable=self.cmd_line_arg, font=("Arial", 14))
        self.cmd_line_entry.grid(row=13, column=0, sticky="ew")

        tk.Button(
            parent, text="Send", bg="blue", fg="white", 
            width=10, command=self.send_button_click
        ).grid(row=14, column=0, pady=5, sticky="w")

    # ----------------------------------------------------------
    # RIGHT COLUMN
    # ----------------------------------------------------------
    def create_simulate_scale(self, parent):
        tk.Label(parent, text="Simulate").grid(row=0, column=0, pady=(0,5))

        frame = tk.Frame(parent)
        frame.grid(row=1, column=0)

        tk.Label(frame, text="True").grid(row=0, column=0, padx=5)
        self.simulate_scale = ttk.Scale(frame, from_=0, to=1, orient="horizontal")
        self.simulate_scale.grid(row=0, column=1, padx=5)
        tk.Label(frame, text="False").grid(row=0, column=2, padx=5)

    def create_recal_scale(self, parent):
        tk.Label(parent, text="Recal Servos").grid(row=2, column=0, pady=(20,5))

        frame = tk.Frame(parent)
        frame.grid(row=3, column=0)

        tk.Label(frame, text="True").grid(row=0, column=0, padx=5)
        self.recal_scale = ttk.Scale(frame, from_=0, to=1, orient="horizontal")
        self.recal_scale.grid(row=0, column=1, padx=5)
        tk.Label(frame, text="False").grid(row=0, column=2, padx=5)

    def create_nrf_buttons(self, parent):
        tk.Button(
            parent, text="NRF Connect", bg="red", fg="white",
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.nrf_button_click
        ).grid(row=4, column=0, pady=10)

        tk.Label(parent, text=f"Baudrate: {self.baudrate}").grid(row=5, column=0)
        tk.Label(parent, text=f"Com Port: {self.com_port}").grid(row=6, column=0)

    def create_mode_buttons(self, parent):
        tk.Button(
            parent, text="Manual Control", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.manual_control_button_click
        ).grid(row=7, column=0, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Plan Movement", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.plan_control_button_click
        ).grid(row=7, column=1, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Controller Mode", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.controller_mode_button_click
        ).grid(row=8, column=0, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Calibrate IMU", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.calibrate_imu_button_click
        ).grid(row=8, column=1, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="PWM Servos", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.pwm_calibrate_servos_button_click
        ).grid(row=9, column=0, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Calibrate HSV", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.calibrate_hsv_button_click
        ).grid(row=9, column=1, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Find Green Ball", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.ai_task_button_click
        ).grid(row=10, column=1, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Calibrate Servos", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.calibrate_servos_button_click
        ).grid(row=10, column=0, pady=BUTTON_YPADDING)

        tk.Button(
            parent, text="Exit", bg="green", fg="white", font=("Arial", 14),
            width=BUTTON_WIDTH, height=BUTTON_HEIGHT,
            command=self.exit_button_click
        ).grid(row=12, column=0, pady=BUTTON_YPADDING)

    def create_command_reference(self, parent):
        tk.Label(parent, text="Pi Diagnostic Commands").grid(row=10, column=0, pady=(15, 5))

        frame = tk.Frame(parent)
        frame.grid(row=11, column=0, sticky="nsew")

        # Show a readable purpose alongside each exact command.
        self.diagnostic_commands = [
            ("System | Throttling status", "vcgencmd get_throttled"),
            ("System | CPU temperature", "vcgencmd measure_temp"),
            ("Camera | Camera detection", "vcgencmd get_camera"),
            ("Memory | GPU memory", "vcgencmd get_mem gpu"),
            ("Memory | ARM memory", "vcgencmd get_mem arm"),
            ("Logs | Voltage warnings", "dmesg | grep -i voltage"),
            ("Logs | Camera warnings", "dmesg | grep -i camera"),
            ("I2C | Scan bus 1", "i2cdetect -y 1"),
            ("Camera | Video devices", "ls /dev/video*"),
            ("USB | Connected devices", "lsusb"),
            ("Processes | CPU snapshot", "top -b -n 1"),
            ("Processes | Memory snapshot",
             "ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head"),
            ("Memory | Usage", "free -h"),
            ("Storage | Disk usage", "df -h"),
            ("Service | Restart camera", "sudo systemctl restart camera"),
            ("Network | Restart networking", "sudo systemctl restart networking"),
            ("System | Reboot Pi", "sudo reboot"),
            ("System | Shut down Pi", "sudo shutdown now")
        ]

        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")
        horizontal_scrollbar = tk.Scrollbar(frame, orient="horizontal")
        horizontal_scrollbar.pack(side="bottom", fill="x")

        self.cmd_listbox = tk.Listbox(
            frame, height=9, width=58,
            yscrollcommand=scrollbar.set,
            xscrollcommand=horizontal_scrollbar.set,
            font=("Arial", 9),
            activestyle="dotbox",
            exportselection=False
        )
        self.cmd_listbox.pack(side="left", fill="both", expand=True)

        scrollbar.config(command=self.cmd_listbox.yview)
        horizontal_scrollbar.config(command=self.cmd_listbox.xview)

        for label, _ in self.diagnostic_commands:
            self.cmd_listbox.insert(tk.END, label)

        self.cmd_listbox.bind("<Double-Button-1>", self.copy_selected_command)

    def copy_selected_command(self, event=None):
        selection = self.cmd_listbox.curselection()
        if selection:
            self.cmd_line_arg.set(self.diagnostic_commands[selection[0]][1])
    
    def create_status_bar(self, parent):
        # ----------------------------------------------------------
        # STATUS OUTPUT BOX
        # ----------------------------------------------------------
        tk.Label(parent, text="Status Output").grid(row=12, column=0, pady=(20,5))

        status_frame = tk.Frame(parent)
        status_frame.grid(row=13, column=0, columnspan=2, sticky="nsew")

        parent.rowconfigure(11, weight=1)
        parent.rowconfigure(13, weight=1)

        # Y Scrollbar
        status_scroll_y = tk.Scrollbar(status_frame, orient="vertical")
        status_scroll_y.pack(side="right", fill="y")

        # X Scrollbar
        status_scroll_x = tk.Scrollbar(status_frame, orient="horizontal")
        status_scroll_x.pack(side="bottom", fill="x")

        self.status_text = tk.Text(
            status_frame,
            height=20,
            width=140,
            font=("Courier", 10),
            yscrollcommand=status_scroll_y.set,
            xscrollcommand=status_scroll_x.set,
            wrap="none",          # IMPORTANT: allows horizontal scrolling
            state="disabled"
        )
        self.status_text.pack(side="left", fill="both")

        status_scroll_y.config(command=self.status_text.yview)
        status_scroll_x.config(command=self.status_text.xview)  

    # ----------------------------------------------------------
    # UPDATE LOOP + STATE
    # ----------------------------------------------------------
    def gui_update(self):
        if self.exit_application:
            return False, self.selected_button

        self.update_idletasks()
        self.update()

        if self.exit_application:
            return False, self.selected_button

        self.update_simulate_scale()
        pi_selection = self.get_pi_selector_value()
        self.update_hostname(pi_selection)
        self.update_username(pi_selection)
        self.update_location(pi_selection)

        # Update SSH indicator
        if self.robot_servo_connection:
            self.ssh_pi_servo_indicator.config(
                text="Servo: Yes",
                bg="green"
            )
        else:
            self.ssh_pi_servo_indicator.config(
                text="Servo: No",
                bg="red"
            )

        if self.robot_camera_connection:
            self.ssh_pi_camera_indicator.config(
                text="Camera: Yes",
                bg="green"
            )
        else:
            self.ssh_pi_camera_indicator.config(
                text="Camera: No",
                bg="red"
            )

        button_actions = {
            "ssh": (True, "ssh"),
            "ssh_both": (True, "ssh_both"),
            "ssh_servo": (True, "ssh_servo"),
            "ssh_camera": (True, "ssh_camera"),
            #"nrf": (True, "nrf"),
            "send": (True, "send"),
            "uninstall_firmware": (True, "uninstall_firmware"),
            "firmware": (True, "firmware"),
            "run_firmware": (True, "run_firmware"),
            "test_accelerometer": (True, "test_accelerometer"),
            "test_camera": (True, "test_camera"),
            "manual_control": (True, "manual_control"),
            "controller_mode": (True, "controller_mode"),
            "calibrate_servos": (True, "calibrate_servos"),
            "calibrate_imu": (True, "calibrate_imu"),
            "pwm_calibrate_servos": (True, "pwm_calibrate_servos"),
            "ai_task": (True, "ai_task"),
            "calibrate_hsv": (True, "calibrate_hsv"),
            "plan_control": (True, "plan_control"),
            "raspi_config": (True, "raspi_config"),
            "reboot": (True, "reboot")
        }

        result = button_actions.get(self.selected_button, (True, "none"))
        self.selected_button = "none"
        return result

    # ----------------------------------------------------------
    # VALUE GETTERS
    # ----------------------------------------------------------
    def get_command(self):
        cmd = self.cmd_line_arg.get()
        self.cmd_line_entry.delete(0, tk.END)
        return cmd + "\n"

    def update_simulate_scale(self):
        if self.robot_servo_connection:
            self.simulate_scale.set(1)
            self.ssh_button.configure(bg="green")
        else:
            self.simulate_scale.set(0)
            self.ssh_button.configure(bg="red")
            #self.nrf_button.configure(bg="red")

    def update_hostname(self, new_hostname):
        self.hostname = new_hostname
        self.ip_label.config(text=f"IP Addr: {self.hostname}")

    def update_username(self, new_username):
        self.username = new_username
        self.username_label.config(text=f"Username: {self.username}")
  
    def update_location(self, new_location):
        self.location = new_location
        self.file_path_label.config(text=f"File Location: {self.location}")

    def get_pi_selector_value(self):
        val = self.pi_selector_scale.get()
        self.pi_selector_scale.set(1 if val >= 0.5 else 0)
        return "pi_robot" if val >= 0.5 else "pi_camera"

    def get_simulate_value(self):
        val = self.simulate_scale.get()
        self.simulate_scale.set(1 if val >= 0.5 else 0)
        return False if val >= 0.5 else True

    def get_recal_value(self):
        val = self.recal_scale.get()
        self.recal_scale.set(1 if val >= 0.5 else 0)
        return False if val >= 0.5 else True

    # ----------------------------------------------------------
    # BUTTON CALLBACKS
    # ----------------------------------------------------------
    def close(self):
        self.destroy()
        self.exit_application = True

    def ssh_button_click(self): self.selected_button = "ssh"
    def ssh_both_button_click(self): self.selected_button = "ssh_both"
    def ssh_servo_button_click(self): self.selected_button = "ssh_servo"
    def ssh_camera_button_click(self): self.selected_button = "ssh_camera"
    def calibrate_servos_button_click(self): self.selected_button = "calibrate_servos"
    def pwm_calibrate_servos_button_click(self): self.selected_button = "pwm_calibrate_servos"
    def calibrate_hsv_button_click(self): self.selected_button = "calibrate_hsv"
    def ai_task_button_click(self): self.selected_button = "ai_task"
    def plan_control_button_click(self): self.selected_button = "plan_control"
    def calibrate_imu_button_click(self): self.selected_button = "calibrate_imu"
    def manual_control_button_click(self): self.selected_button = "manual_control"
    def controller_mode_button_click(self): self.selected_button = "controller_mode"
    def send_button_click(self): self.selected_button = "send"
    def firmware_button_click(self): self.selected_button = "firmware"
    def run_firmware_button_click(self): self.selected_button = "run_firmware"
    def uninstall_firmware_button_click(self): self.selected_button = "uninstall_firmware"
    def run_raspi_config_button_click(self): self.selected_button = "raspi_config"
    def run_reboot_button_click(self): self.selected_button = "reboot"
    def test_accelerometer_button_click(self): self.selected_button = "test_accelerometer"
    def test_camera_button_click(self): self.selected_button = "test_camera"
    def exit_button_click(self): self.selected_button = "exit"; self.close()
