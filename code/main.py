import cmd
import sys
import threading
import configparser
import time
import numpy as np
sys.path.insert(0, '/Users/andre/Github/humanoid-robot/code/')

# Simulated Firmware
from _firmware.robot import *

# Import GUIs
from GUIs.startup_gui import *
from GUIs.manual_control_gui import *
from GUIs.controller_mode_gui import *
from GUIs.calibrate_servos_gui import Calibrate_Servos_GUI
from GUIs.pwm_calibrate_servos_gui import PWM_Calibrate_Servos_GUI
from GUIs.plan_control_gui import Plan_Control_GUI
from GUIs.hsv_tuner_gui import *
from GUIs.utilities.utils import *

# Import equipment
from equipment.ssh_tx_comms import *
from equipment.ssh_manager import *
from globals import *

# Import utilities
from _firmware.utility_functions.kinematics_pi import *
from _firmware.utility_functions.movement_profiles import *
from utilities.camera_receiver import CameraReceiver
from utilities.write_to_file import *

# Import AI 
from ai_tasks.ai_find_ball import Find_Ball

DEBUG_PRINT_STATEMENT = False
    

class RobotControllerAPI:
    """
    Main application controller.
    Handles:
    - GUI screen switching
    - SSH communication
    - Simulated robot mode
    - Manual control logic (sliders, kinematics, walking)
    - Controller mode
    - Camera streaming
    """
    def __init__(self):

        # Create main Tkinter window
        self.root = tk.Tk()
        self.root.title("Humanoid Robot Controller")

        # -------------------------------
        # INITIAL ROBOT STATE
        # -------------------------------
        self.id = ID
        self.new()

        # Last known servo angles (12 servos)
        self.last_all_leg_angles = [90] * NUMBER_OF_LEG_SERVOS
        self.last_all_body_angles = [90] * NUMBER_OF_BODY_SERVOS
        self.last_all_pwm_settings = None

        # Build standing pose
        self.standing_array = build_stand_still_array(WALKING_HEIGHT)
        left_leg_angles = self.standing_array[0][:6]   # first 6
        right_leg_angles = self.standing_array[0][6:12]  # next 6
        #left_arm_angles = self.standing_array[0][6:9]  # next 3
        #right_arm_angles = self.standing_array[0][15:18]  # next 3

        # Compute starting foot positions
        left_leg_pos = compute_forward_leg_kinematics(left_leg_angles, "left")
        right_leg_pos = compute_forward_leg_kinematics(right_leg_angles, "right")
        starting_leg_pos = left_leg_pos + right_leg_pos

        # -------------------------------
        # GUI SCREENS
        # -------------------------------
        self.screens = {
            "startup": Startup_GUI(GUI_WIDTH, GUI_HEIGHT, self.host_name, self.username, self.firmware_remote_location, COM_PORT, BAUDRATE, self.root),

            "manual": Manual_Control_GUI(GUI_WIDTH, GUI_HEIGHT,self.standing_array[0], starting_leg_pos, self.root),

            "controller": Controller_Mode_GUI(GUI_WIDTH, GUI_HEIGHT, self.root),
            "calibrate_hsv": HSV_Tuner_GUI(GUI_WIDTH//2, GUI_HEIGHT, self.root),
            "calibrate": Calibrate_Servos_GUI(GUI_WIDTH, GUI_HEIGHT, self.root),
            "pwm_calibrate": PWM_Calibrate_Servos_GUI(GUI_WIDTH, GUI_HEIGHT, self.root), # Reusing the same GUI for PWM calibration
            "plan_control": Plan_Control_GUI(GUI_WIDTH, GUI_HEIGHT, self.standing_array[0], starting_leg_pos, self.root)
        }

        self.current_screen = "startup"
        self.running = True
        self.last_steady_cam = False
        self.profile_playback = None

        # Show startup screen
        self.screens[self.current_screen].pack(fill="both", expand=True)

        # -------------------------------
        # SSH MANAGER SETUP
        # -------------------------------
        self.ssh = SSHManager()
        self.ssh.add_target("pi_robot", self.host_name, self.username, self.password, self.firmware_remote_location)
        self.ssh.add_target("pi_camera", self.host_name_camera, self.username_camera, self.password_camera, self.firmware_remote_location_camera)

        # Convenience handles
        self.ssh.tx_robot = self.ssh.targets["pi_robot"]
        self.ssh.tx_camera = self.ssh.targets["pi_camera"]

        # Default SSH target
        self.ssh.select_general("pi_robot")

        # Camera receiver thread
        self.receiver = None

        # Manual control state flag
        self.manual_control_started = False

        self.imu_buffer = ""
        self.imu_array = []

        # -------------------------------
        # COMMAND DISPATCH TABLE
        # -------------------------------
        self.dispatch = {
            "ssh": lambda: self.run_connect_ssh(),
            "ssh_both": lambda: self.run_connect_ssh(),
            "ssh_servo": lambda: self.run_connect_servo_ssh(),
            "ssh_camera": lambda: self.run_connect_camera_ssh(),

            "send": lambda: self.safe_ssh(
                self.ssh.tx_general, "send_command",
                self.ssh.tx_general.send_command,
                self.screens["startup"].get_command()
            ),

            "firmware": lambda: self.safe_ssh(
                self.ssh.tx_general, "install_firmware",
                self.ssh.tx_general.install_firmware,
                self.firmware_local_location, self.ssh.tx_general.file_location_on_pi
            ),

            "run_firmware": lambda: self.safe_ssh(
                self.ssh.tx_general, "run_firmware",
                self.ssh.tx_general.run_firmware,
                self.ssh.tx_general.file_location_on_pi
            ),

            "test_accelerometer": lambda: self.safe_ssh(
                self.ssh.tx_robot, "test_accelerometer",
                self.run_test_accelerometer
            ),

            "calibrate_imu": lambda: self.safe_ssh(
                self.ssh.tx_robot, "calibrate_imu",
                self.run_calibrate_imu
            ),

            "test_camera": lambda: self.safe_ssh(
                self.ssh.tx_camera, "test_camera",
                self.run_test_camera, True
            ),

            "uninstall_firmware": lambda: self.safe_ssh(
                self.ssh.tx_general, "uninstall_firmware",
                self.ssh.tx_general.uninstall_firmware,
                self.ssh.tx_general.file_location_on_pi
            ),

            "raspi_config": lambda: self.safe_ssh(
                self.ssh.tx_general, "raspi_config",
                self.ssh.tx_general.run_config,
                self.ssh.tx_general.file_location_on_pi
            ),

            "reboot": lambda: self.safe_ssh(
                self.ssh.tx_general, "reboot",
                self.ssh.tx_general.run_reboot,
                self.ssh.tx_general.file_location_on_pi
            )
        }

        # AI Variables
        self.last_ai_button_pressed = "None"
        self.last_left_leg_direction = 0
        self.last_right_leg_direction = 0

    # ----------------------------------------------------------
    # UNUSED PLACEHOLDERS (future expansion)
    # ----------------------------------------------------------
    def new(self): 
        self.main_folder = os.path.dirname(__file__)
        self.utilities_folder = os.path.join(self.main_folder, 'utilities')
        self.custom_profiles_folder = os.path.join(self.utilities_folder, 'custom_profiles')
        self.configuration_folder = os.path.join(self.main_folder, 'configurations')
        self.id_folder = os.path.join(self.configuration_folder, str(self.id))
        self.filename = "configuration.ini"
        self.full_file_path = os.path.join(self.id_folder, self.filename)

        self.config = configparser.ConfigParser()
        self.config.read(self.full_file_path)

        self.getConfigurationVariables()

    def load(self): pass

    def send_firmware_gait_command(self, command, step_length, num_steps, speed):
        if not FIRMWARE_KINEMATICS or self.simulate or not self.ssh.tx_robot.connection:
            return False

        step_length_tenths = int(round(step_length * 10))
        gait_command = "{}{:02d}{:02d}{:03d}\n".format(
            command, step_length_tenths, num_steps, speed
        )
        self.ssh.tx_robot.send_user_input(gait_command)
        return True

    def getConfigurationVariables(self):
        self.host_name = self.config.get("HUMANOID_VARS", "HOSTNAME")
        self.host_name_camera = self.config.get("HUMANOID_VARS", "HOSTNAME_CAMERA")
        self.username = self.config.get("HUMANOID_VARS", "USERNAME")
        self.username_camera = self.config.get("HUMANOID_VARS", "USERNAME_CAMERA")
        self.password = self.config.get("HUMANOID_VARS", "PASSWORD")
        self.password_camera = self.config.get("HUMANOID_VARS", "PASSWORD_CAMERA")

        self.firmware_local_location = self.config.get("HUMANOID_VARS", "FIRMWARE_LOCAL_LOCATION")
        self.firmware_remote_location = self.config.get("HUMANOID_VARS", "FIRMWARE_REMOTE_LOCATION")
        self.firmware_remote_location_camera = self.config.get("HUMANOID_VARS", "FIRMWARE_REMOTE_LOCATION_CAMERA")  

        self.instruments_remote_location = self.config.get("HUMANOID_VARS", "INSTRUMENTS_REMOTE_LOCATION")
        self.instruments_remote_location_camera = self.config.get("HUMANOID_VARS", "INSTRUMENTS_REMOTE_LOCATION_CAMERA")

    # ----------------------------------------------------------
    # EVENT HANDLING (button presses)
    # ----------------------------------------------------------
    def events(self, button):
        # -------------------------------
        # STARTUP SCREEN EVENTS
        # -------------------------------
        if self.current_screen == "startup":
            if button == "manual_control":
                if not self.ssh.tx_robot.connection:
                    self.simulate = True
                    print_status(self.screens[self.current_screen], "No SSH Connection Established! Entering SIMULATION MODE.")

                # SIMULATE MODE
                if self.simulate:
                    self.robot = Robot(False, self.simulate)

                # REAL ROBOT MODE
                else:
                    self.robot = None
                    #self.recal_servos = self.screens["startup"].get_recal_value()  # Update recalibration setting
                    self.ssh.tx_robot.run_manual_control(self.firmware_remote_location, 0)
                    print_status(self.screens[self.current_screen], self.ssh.tx_robot.print_statements)
                    self.ssh.tx_robot.print_statements.clear()

                self.manual_control_started = True
                self.switch_screen("manual")

            elif button == "controller_mode":
                if not self.ssh.tx_robot.connection:
                    self.simulate = True
                    print_status(self.screens[self.current_screen], "No SSH Connection Established! Entering SIMULATION MODE.")

                # SIMULATE MODE
                if self.simulate:
                    self.robot = Robot(False, self.simulate)

                # REAL ROBOT MODE
                else:
                    self.robot = None
                    self.ssh.tx_robot.run_manual_control(self.firmware_remote_location, 0)
                    
                self.manual_control_started = True    
                self.switch_screen("controller")

            elif button == "calibrate_servos":
                # SIMULATE MODE
                if self.simulate:
                    self.robot = Robot(False, self.simulate)

                # REAL ROBOT MODE
                else:
                    self.robot = None
                    self.ssh.tx_robot.run_calibrate_servos(self.firmware_remote_location, 0)

                self.manual_control_started = True  
                self.switch_screen("calibrate")

            elif button == "pwm_calibrate_servos":
                # SIMULATE MODE
                if self.simulate:
                    self.robot = Robot(False, self.simulate)

                # REAL ROBOT MODE
                else:
                    self.robot = None
                    self.ssh.tx_robot.run_pwm_calibrate_servos(self.firmware_remote_location, 0)

                self.manual_control_started = True 
                self.switch_screen("pwm_calibrate")

            elif button == "calibrate_hsv":
                print_status(self.screens[self.current_screen], "Starting Task: Calibrate HSV")
                if self.simulate:
                    print_status(self.screens[self.current_screen], "Starting Simulation...")
                    self.robot = Robot(False, self.simulate)
                    self.switch_screen("calibrate_hsv")
                else:
                    self.robot = None
                    print_status(self.screens[self.current_screen], "Entering calibration for hsv...")
                    self.run_calibrate_hsv() 
                    self.switch_screen("calibrate_hsv")

            elif button == "ai_task":
                print_status(self.screens[self.current_screen], "Starting AI Task: Find the Ball")
                if self.simulate:
                    self.robot = Robot(False, self.simulate)
                else:
                    self.robot = None
                    print_status(self.screens[self.current_screen], "Entering manual control mode for AI test...")
                    self.run_ai_test()

            elif button == "plan_control":
                if self.simulate:
                    self.robot = Robot(False, self.simulate)
                else:
                    self.robot = None
                    self.ssh.tx_robot.run_manual_control(self.firmware_remote_location, 0)
                
                self.manual_control_started = True
                self.switch_screen("plan_control")

        # -------------------------------
        # MANUAL CONTROL EVENTS
        # -------------------------------
        elif self.current_screen == "manual":
            speed = set_speed_val(self, self.screens["manual"].get_speed())
            num_steps = set_num_steps_val(self, self.screens["manual"].get_num_steps())
            step_length = set_step_length_val(self, self.screens["manual"].get_step_length())

            if button == "walk_forward":
                if not self.send_firmware_gait_command("wfw", step_length, num_steps, speed):
                    movement = build_walk_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                    for step in movement:
                        self.last_all_body_angles = self.send_body_commands(step)
                        user_input = input("Press Enter to continue to the next step or type 'exit' to stop: ")

                        #if self.ssh.tx_robot.connection:
                        #    response = self.ssh.tx_robot.receive_response()
                        #    if response:
                        #        if self.get_imu_data_readback(self.screens[self.current_screen], response):
                        #            pass
                        #        else:
                        #            print_status(self.screens[self.current_screen], f"Received response from Camera: {response}")

            elif button == "walk_backward":
                if not self.send_firmware_gait_command("wbw", step_length, num_steps, speed):
                    movement = build_walk_array(BACKWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                    for step in movement:
                        self.last_all_body_angles = self.send_body_commands(step)
            
            elif button == "turn_right":
                if not self.send_firmware_gait_command("wfr", step_length, num_steps, speed):
                    movement = build_turn_right_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                    for step in movement:
                        self.last_all_body_angles = self.send_body_commands(step)

            elif button == "turn_left":
                if not self.send_firmware_gait_command("wfl", step_length, num_steps, speed):
                    movement = build_turn_left_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                    for step in movement:
                        self.last_all_body_angles = self.send_body_commands(step)

            # Standing still
            elif button == "stand":
                movement = build_stand_still_array(WALKING_HEIGHT)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

                if movement:
                    stand_angles = movement[-1]
                    manual_screen = self.screens["manual"]
                    set_all_slider_angles(manual_screen, stand_angles[:12])
                    set_all_slider_arm_angles(manual_screen, stand_angles[12:18])
                    set_all_slider_head_angles(manual_screen, stand_angles[18:20])
                    set_all_slider_pos(manual_screen, STANDING_POS)

                    stand_shift_values = [FOOT_X_CENTER, 0, WALKING_HEIGHT]
                    for index, value in enumerate(stand_shift_values):
                        manual_screen.walking_params.sliders[index].set(value)
                        manual_screen.walking_params._update_label(index, value)
                    manual_screen.last_shift_values = stand_shift_values
 
            # Exit manual mode
            elif button == "exit":
                self.manual_control_started = False
                self.switch_screen("startup")

        # -------------------------------
        # CONTROLLER MODE EVENTS
        # -------------------------------
        elif self.current_screen == "controller":
            step_length = 2
            num_steps = 1
            speed = 25
            # TODO need to add only a single attempt
            #if self.receiver == None:
            #    self.run_test_camera(False)

            if button == "walk_forward":
                movement = build_walk_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "walk_backward":
                movement = build_walk_array(BACKWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "turn_right":
                movement = build_turn_right_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "turn_left":
                movement = build_turn_left_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "stand":
                movement = build_stand_still_array(WALKING_HEIGHT)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "camera":
                self.receiver.camera_visible = not self.receiver.camera_visible
            
            elif button == "accel":
                self.run_test_accelerometer()
                
            if button == "exit":
                self.switch_screen("startup")

        # -------------------------------
        # Calibrate MODE EVENTS
        # -------------------------------
        elif self.current_screen == "calibrate":
            if button == "calibrate":
                angles = get_all_slider_angles(self.screens["calibrate"])
                print_status(self.screens[self.current_screen], "Saving calibration offsets: {angles}")
                write_cal_data(angles, self.id)
                self.switch_screen("startup")

            elif button == "exit":
                self.switch_screen("startup")

        # -------------------------------
        # Pwm Calibrate MODE EVENTS
        # -------------------------------
        elif self.current_screen == "pwm_calibrate":
            if button == "pwm_calibrate":
                angles = get_all_slider_angles(self.screens["pwm_calibrate"])
                pwm_min_settings, pwm_max_settings = self.screens["pwm_calibrate"].get_pwm_min_max_values()

                pwm_enabled_states = self.screens["pwm_calibrate"].get_pwm_enabled_flags()  # Get the enabled/disabled states of each servo (for future use)
                write_pwm_calibration_data(pwm_min_settings, pwm_max_settings, pwm_enabled_states, self.id)  # Save PWM settings
                self.switch_screen("startup")
            elif button == "exit":
                self.switch_screen("startup")

        # -------------------------------
        # Plan Control MODE EVENTS
        # -------------------------------
        elif self.current_screen == "plan_control":
            if button == "stop_custom_profile":
                self.stop_custom_profile_playback()
            elif button == "run_custom_profile":
                plan_screen = self.screens["plan_control"]
                filename = plan_screen.get_selected_profile_path()
                if filename:
                    filename = os.path.basename(filename)
                    full_file_path = os.path.join(self.custom_profiles_folder, filename)
                    if not os.path.isfile(full_file_path):
                        print_status(plan_screen, f"Profile not found: {filename}")
                        return

                    keyframes = load_custom_profile_from_ini(full_file_path)
                    if not keyframes:
                        print_status(plan_screen, "Profile contains no valid saved positions.")
                        return

                    self.start_custom_profile_playback(
                        plan_screen,
                        keyframes,
                        plan_screen.get_pattern_speed()
                    )
                else:
                    print_status(plan_screen, "No profile selected.")

        elif self.current_screen == "calibrate_hsv":
            if button == "save":
                print_status(self.screens[self.current_screen], self.screens[self.current_screen].wall_hsv)
                write_hsv_wall_data(self.screens[self.current_screen].wall_hsv)

                print_status(self.screens[self.current_screen], self.screens[self.current_screen].ball_hsv)
                write_hsv_ball_data(self.screens[self.current_screen].ball_hsv)
                
        # ------
        # -------------------------
        # DISPATCH COMMANDS
        # -------------------------------
        if button not in ("none", "run_custom_profile", "stop_custom_profile"):
            print_status(self.screens[self.current_screen], f"Running {button}...")
        action = self.dispatch.get(button)
        if action:
            print_statements = action()
            if print_statements:
                for msg in print_statements:
                    print_status(self.screens[self.current_screen], msg)
            if button == "firmware" and self.ssh.tx_general.connection:
                target_name = (
                    "servo" if self.ssh.tx_general is self.ssh.tx_robot
                    else "camera"
                )
                self.update_firmware_crc_status(target_name, self.ssh.tx_general)

    # ----------------------------------------------------------
    # MAIN UPDATE LOOP (runs every frame)
    # ----------------------------------------------------------
    def apply_manual_shift_delta(self, screen, mode):
        shift_values = [float(slider.get()) for slider in screen.walking_params.sliders[:3]]
        previous_values = screen.last_shift_values
        shift_delta = [
            shift_values[0] - previous_values[0],
            shift_values[1] - previous_values[1],
            shift_values[2] - previous_values[2]
        ]
        if not any(abs(delta) > 1e-6 for delta in shift_delta):
            return

        if mode == "Angles":
            leg_angles = get_all_slider_angles(screen)
            current_positions = (
                compute_forward_leg_kinematics(leg_angles[:6], "left")
                + compute_forward_leg_kinematics(leg_angles[6:12], "right")
            )
        else:
            current_positions = get_all_slider_pos(screen)

        targets = [
            current_positions[LEFT_FOOT_X] + shift_delta[0],
            current_positions[LEFT_FOOT_Y] + shift_delta[1],
            current_positions[LEFT_FOOT_Z] + shift_delta[2],
            current_positions[RIGHT_FOOT_X] + shift_delta[0],
            current_positions[RIGHT_FOOT_Y] + shift_delta[1],
            current_positions[RIGHT_FOOT_Z] + shift_delta[2]
        ]
        limits = [
            (FOOT_X_MIN, FOOT_X_MAX),
            (FOOT_Y_MIN, FOOT_Y_MAX),
            (FOOT_Z_MIN, FOOT_Z_MAX),
            (FOOT_X_MIN, FOOT_X_MAX),
            (FOOT_Y_MIN, FOOT_Y_MAX),
            (FOOT_Z_MIN, FOOT_Z_MAX)
        ]
        targets = [
            max(minimum, min(maximum, target))
            for target, (minimum, maximum) in zip(targets, limits)
        ]

        left_angles = compute_inverse_leg_kinematics(*targets[:3], "left")
        right_angles = compute_inverse_leg_kinematics(*targets[3:], "right")
        if left_angles is None or right_angles is None:
            for index, value in enumerate(previous_values):
                screen.walking_params.sliders[index].set(value)
                screen.walking_params._update_label(index, value)
            print_status(screen, "Shift ignored: target is outside the reachable leg range.")
            return

        set_all_slider_pos(screen, targets)
        set_all_slider_angles(screen, left_angles + right_angles)
        screen.last_shift_values = shift_values

    def apply_controller_shift_delta(self, screen):
        shift_values = list(screen.get_shift_values())
        previous_values = screen.last_shift_values
        shift_delta = [
            current - previous
            for current, previous in zip(shift_values, previous_values)
        ]
        if not any(abs(delta) > 1e-6 for delta in shift_delta):
            return

        body_angles = self.last_all_body_angles
        current_positions = (
            compute_forward_leg_kinematics(body_angles[:6], "left")
            + compute_forward_leg_kinematics(body_angles[9:15], "right")
        )
        targets = [
            current_positions[LEFT_FOOT_X] + shift_delta[0],
            current_positions[LEFT_FOOT_Y] + shift_delta[1],
            current_positions[LEFT_FOOT_Z] + shift_delta[2],
            current_positions[RIGHT_FOOT_X] + shift_delta[0],
            current_positions[RIGHT_FOOT_Y] + shift_delta[1],
            current_positions[RIGHT_FOOT_Z] + shift_delta[2]
        ]
        limits = [
            (FOOT_X_MIN, FOOT_X_MAX),
            (FOOT_Y_MIN, FOOT_Y_MAX),
            (FOOT_Z_MIN, FOOT_Z_MAX),
            (FOOT_X_MIN, FOOT_X_MAX),
            (FOOT_Y_MIN, FOOT_Y_MAX),
            (FOOT_Z_MIN, FOOT_Z_MAX)
        ]
        targets = [
            max(minimum, min(maximum, target))
            for target, (minimum, maximum) in zip(targets, limits)
        ]

        left_angles = compute_inverse_leg_kinematics(*targets[:3], "left")
        right_angles = compute_inverse_leg_kinematics(*targets[3:], "right")
        if left_angles is None or right_angles is None:
            screen.reset_shift_values(previous_values)
            print_status(
                screen,
                "Controller shift ignored: target is outside the reachable leg range."
            )
            return

        full_body_angles = (
            left_angles + body_angles[6:9]
            + right_angles + body_angles[15:18]
        )
        self.last_all_body_angles = self.send_body_commands(full_body_angles)
        screen.last_shift_values = shift_values

    def send_profile_pose(self, screen, leg_angles):
        arm_angles = get_all_slider_arm_angles(screen)
        head_angles = get_all_slider_head_angles(screen)
        full_pose = leg_angles + arm_angles + head_angles
        self.last_all_body_angles = self.send_body_commands(full_pose)
        set_all_slider_angles(screen, leg_angles)
        left_pos = compute_forward_leg_kinematics(leg_angles[:6], "left")
        right_pos = compute_forward_leg_kinematics(leg_angles[6:12], "right")
        set_all_slider_pos(screen, list(left_pos + right_pos))

    def start_custom_profile_playback(self, screen, keyframes, speed_scale):
        if self.profile_playback is not None:
            print_status(screen, "A custom profile is already playing.")
            return
        if not 0.25 <= speed_scale <= 2.0:
            print_status(screen, "Overall move speed must be between 0.25x and 2.0x.")
            return

        self.profile_playback = {
            "screen": screen,
            "keyframes": keyframes,
            "next_index": 0,
            "current_angles": get_all_slider_angles(screen),
            "speed_scale": speed_scale,
            "after_id": None
        }
        screen.set_playback_running(True)
        print_status(
            screen,
            "Playing {} position(s) at {:.1f}x move speed. Holds use their saved duration.".format(
                len(keyframes), speed_scale
            )
        )
        self.start_next_profile_transition()

    def start_next_profile_transition(self):
        playback = self.profile_playback
        if playback is None:
            return

        if playback["next_index"] >= len(playback["keyframes"]):
            screen = playback["screen"]
            self.profile_playback = None
            screen.set_playback_running(False)
            print_status(screen, "Custom profile playback complete.")
            return

        keyframe = playback["keyframes"][playback["next_index"]]
        playback["next_index"] += 1
        playback["start_angles"] = list(playback["current_angles"])
        playback["target_angles"] = keyframe["angles"]
        playback["move_duration"] = keyframe["move_time"] / playback["speed_scale"]
        playback["hold_duration"] = keyframe["hold_time"]
        playback["move_started"] = time.monotonic()

        if playback["move_duration"] <= 0:
            playback["current_angles"] = list(playback["target_angles"])
            self.send_profile_pose(playback["screen"], playback["current_angles"])
            self.schedule_profile_hold(playback)
        else:
            self.profile_playback_tick()

    def profile_playback_tick(self):
        playback = self.profile_playback
        if playback is None:
            return

        elapsed = time.monotonic() - playback["move_started"]
        fraction = min(1.0, elapsed / playback["move_duration"])
        angles = [
            start + (target - start) * fraction
            for start, target in zip(playback["start_angles"], playback["target_angles"])
        ]
        self.send_profile_pose(playback["screen"], angles)

        if fraction >= 1.0:
            playback["current_angles"] = list(playback["target_angles"])
            self.schedule_profile_hold(playback)
        else:
            playback["after_id"] = self.root.after(50, self.profile_playback_tick)

    def schedule_profile_hold(self, playback):
        delay_ms = int(round(playback["hold_duration"] * 1000))
        playback["after_id"] = self.root.after(
            delay_ms, self.start_next_profile_transition
        )

    def stop_custom_profile_playback(self):
        playback = self.profile_playback
        if playback is None:
            return

        if playback["after_id"] is not None:
            self.root.after_cancel(playback["after_id"])
        screen = playback["screen"]
        self.profile_playback = None
        screen.set_playback_running(False)
        print_status(screen, "Custom profile playback stopped.")

    def screen_update(self):
        screen = self.screens[self.current_screen]

        # -------------------------------
        # STARTUP SCREEN UPDATE
        # -------------------------------
        if self.current_screen == "startup":

            # Read GUI values
            self.simulate = screen.get_simulate_value()
            pi_selection = screen.get_pi_selector_value()

            # Update SSH target
            self.ssh.select_general(pi_selection)

            # Update GUI labels
            if pi_selection == "pi_robot":
                screen.update_hostname(self.ssh.tx_robot.hostname)
                screen.update_username(self.ssh.tx_robot.username)
                screen.update_location(self.ssh.tx_robot.file_location_on_pi)
            else:
                screen.update_hostname(self.ssh.tx_camera.hostname)
                screen.update_username(self.ssh.tx_camera.username)
                screen.update_location(self.ssh.tx_camera.file_location_on_pi)

        else:
            screen = self.screens[self.current_screen]

            if self.current_screen == "manual":
                steady_cam_gui_var = self.screens[self.current_screen].get_steady_camera()
                if self.last_steady_cam != steady_cam_gui_var:
                    if steady_cam_gui_var:
                        #self.send_head_commands([70,70])
                        self.send_special_command("scy\n")
                    else:
                        self.send_special_command("scn\n")
                self.last_steady_cam = steady_cam_gui_var
            # 1. Read mode
            mode = screen.get_mode()

            # Do not initialize kinematics and sliders for non-slider screens
            profile_playing = (
                self.current_screen == "plan_control"
                and self.profile_playback is not None
            )
            if (
                self.current_screen != "calibrate_hsv"
                and self.current_screen != "controller"
                and not profile_playing
            ):
                if self.current_screen == "manual":
                    self.apply_manual_shift_delta(screen, mode)

                # 2. Compute kinematics
                if mode == "Angles":
                    leg_angles = get_all_slider_angles(screen)
                    left_leg_angles  = leg_angles[0:6]
                    right_leg_angles = leg_angles[6:12]

                    arm_angles = get_all_slider_arm_angles(screen)
                    left_arm_angles = arm_angles[0:3]
                    right_arm_angles = arm_angles[3:6]
                    
                    head_angles = get_all_slider_head_angles(screen)

                    all_angles = left_leg_angles + left_arm_angles + right_leg_angles + right_arm_angles
    
                    left_pos  = compute_forward_leg_kinematics(left_leg_angles, "left")
                    right_pos = compute_forward_leg_kinematics(right_leg_angles, "right")
                    left_arm_pos = compute_forward_arm_kinematics(left_arm_angles, "left")
                    right_arm_pos = compute_forward_arm_kinematics(right_arm_angles, "right")

                    set_all_slider_pos(screen, left_pos + right_pos)
                    set_all_slider_arm_angles(screen, left_arm_angles + right_arm_angles)

                elif mode == "Kinematics":
                    leg_pos = get_all_slider_pos(screen)
            
                    left_angles = compute_inverse_leg_kinematics(leg_pos[0], leg_pos[1], leg_pos[2], "left")
                    right_angles = compute_inverse_leg_kinematics(leg_pos[3], leg_pos[4], leg_pos[5], "right")
                    left_arm_angles = compute_inverse_arm_kinematics(0, 3, 7, "left")
                    right_arm_angles = compute_inverse_arm_kinematics(0, 3, 7, "right")
                    
                    # Replace None values with last known angles
                    left_angles = self.check_is_none(left_angles, self.last_all_body_angles, "left")
                    right_angles = self.check_is_none(right_angles, self.last_all_body_angles, "right")

                    leg_angles = left_angles + right_angles
                    arm_angles = left_arm_angles + right_arm_angles
                    
                    all_angles = left_angles + left_arm_angles + right_angles + right_arm_angles

                    set_all_slider_angles(screen, leg_angles)
                    set_all_slider_arm_angles(screen, arm_angles)

                # 3. Send servo commands
                if self.current_screen == "pwm_calibrate" and not self.simulate:
                    pwm_settings = screen.get_all_pwm_settings()
                    self.last_all_leg_angles = self.send_pwm_leg_commands(
                        pwm_settings, leg_angles
                    )
                elif self.simulate:
                    self.robot.set_all_angles(leg_angles + [90, 90, 90] + [90, 90, 90] + head_angles)
                    self.robot.update()
                else:
                    self.last_all_body_angles = self.send_body_commands(all_angles)
                    #self.last_all_head_angles = self.send_head_commands(head_angles)
        
            elif self.current_screen == "calibrate_hsv":
                if self.simulate:
                    pass
                else:
                    wall_hsv = self.screens[self.current_screen].get_wall_hsv_values()
                    self.receiver.wall_lower_hsv = np.array([wall_hsv[0], wall_hsv[1], wall_hsv[2]])
                    self.receiver.wall_upper_hsv = np.array([wall_hsv[3], wall_hsv[4], wall_hsv[5]])

                    ball_hsv = self.screens[self.current_screen].get_ball_hsv_values()
                    self.receiver.ball_lower_hsv = np.array([ball_hsv[0], ball_hsv[1], ball_hsv[2]])
                    self.receiver.ball_upper_hsv = np.array([ball_hsv[3], ball_hsv[4], ball_hsv[5]])

            elif self.current_screen == "controller":
                print("controller here")

        # -------------------------------
        # SSH RESPONSE HANDLING
        # -------------------------------

        if self.ssh.tx_camera.connection:
            response = self.ssh.tx_camera.receive_response()
            if response:
                print_status(self.screens[self.current_screen], f"Received response from Camera: {response}")

        self.print_response(self.screens[self.current_screen])
        """
        if self.ssh.tx_robot.connection:
            response = self.ssh.tx_robot.receive_response()
            if response:
                if self.get_imu_data_readback(self.screens[self.current_screen], response):
                    pass
                else:
                    print_status(self.screens[self.current_screen], f"Received response from Camera: {response}")
       """
        result = screen.gui_update()
        if self.current_screen == "controller":
            self.apply_controller_shift_delta(screen)
        return result

    # ----------------------------------------------------------
    # DRAW (optional per-screen drawing)
    # ----------------------------------------------------------
    def draw(self):
        screen = self.screens[self.current_screen]
        if hasattr(screen, "draw"):
            screen.draw()

    # ----------------------------------------------------------
    # MAIN APPLICATION LOOP
    # ----------------------------------------------------------
    def run(self):
        self.new()
        while self.running:
            self.running, button = self.screen_update()
            self.events(button)
            self.draw()

    # ----------------------------------------------------------
    # SCREEN SWITCHING
    # ----------------------------------------------------------
    def switch_screen(self, screen_name):
        if self.profile_playback is not None and screen_name != "plan_control":
            self.stop_custom_profile_playback()
        self.screens[self.current_screen].pack_forget()
        self.current_screen = screen_name
        self.screens[self.current_screen].pack(fill="both", expand=True)

    # ----------------------------------------------------------
    # SSH CONNECTION HANDLING
    # ----------------------------------------------------------
    def safe_ssh(self, target, action_name, func, *args, **kwargs):
        """
        Safely executes an SSH action.
        Returns a list of print statements collected by the SSH object.
        """
        # Not connected
        if not target.connection:
            msg = f"[SSH ERROR] Cannot run '{action_name}': {target.hostname} is not connected."
            print_status(self.screens[self.current_screen], msg)
            target.print_statements.append(msg)

            # return + clear
            result = list(target.print_statements)
            target.print_statements.clear()
            return result

        try:
            # Run the SSH action
            func(*args, **kwargs)

        except Exception as e:
            msg = f"[SSH ERROR] '{action_name}' failed: {e}"
            print_status(self.screens[self.current_screen], msg)
            target.print_statements.append(msg)

        # ALWAYS return the collected print statements
        result = list(target.print_statements)
        target.print_statements.clear()
        return result

    # ----------------------------------------------------------
    # Run Buttons
    # ----------------------------------------------------------
    def run_connect_ssh(self):
        self.run_connect_servo_ssh()
        self.run_connect_camera_ssh()

    def update_firmware_crc_status(self, target_name, target):
        startup_screen = self.screens["startup"]
        try:
            local_crc, remote_crc = target.get_firmware_crc32(
                self.firmware_local_location,
                target.file_location_on_pi
            )
            startup_screen.update_firmware_crc(
                target_name, local_crc=local_crc, remote_crc=remote_crc
            )
            result = "match" if local_crc == remote_crc else "does not match"
            print_status(
                startup_screen,
                "Firmware CRC32 {}: local {} / remote {} ({})".format(
                    target_name, local_crc, remote_crc, result
                )
            )
        except Exception as e:
            startup_screen.update_firmware_crc(target_name, error=str(e))
            print_status(
                startup_screen,
                "Unable to compare {} firmware CRC32: {}".format(target_name, e)
            )

    def run_connect_servo_ssh(self):
        try:
            self.ssh.tx_robot.connect_ssh()
            if self.ssh.tx_robot.connection:
                print_status(self.screens[self.current_screen], "Successfully connected to servo control Raspberry Pi via SSH.")
                self.screens["startup"].robot_servo_connection = True
                self.update_firmware_crc_status("servo", self.ssh.tx_robot)
            else:
                print_status(self.screens[self.current_screen], "Failed to connect to servo control Raspberry Pi via SSH.")
                self.screens["startup"].robot_servo_connection = False
                self.screens["startup"].update_firmware_crc(
                    "servo", error="SSH connection failed"
                )
        except Exception as e:
            self.screens["startup"].robot_servo_connection = False
            self.screens["startup"].update_firmware_crc("servo", error=str(e))
            print_status(self.screens[self.current_screen], f"Error connecting to servo control Raspberry Pi: {e}")

    def run_connect_camera_ssh(self):
        try:
            self.ssh.tx_camera.connect_ssh()
            if self.ssh.tx_camera.connection:
                print_status(self.screens[self.current_screen], "Successfully connected to camera Raspberry Pi via SSH.")
                self.screens["startup"].robot_camera_connection = True
                self.update_firmware_crc_status("camera", self.ssh.tx_camera)
            else:
                print_status(self.screens[self.current_screen], "Failed to connect to camera Raspberry Pi via SSH.")
                self.screens["startup"].robot_camera_connection = False
                self.screens["startup"].update_firmware_crc(
                    "camera", error="SSH connection failed"
                )

        except Exception as e:
            self.screens["startup"].robot_camera_connection = False
            self.screens["startup"].update_firmware_crc("camera", error=str(e))
            print_status(self.screens[self.current_screen], f"Error connecting to camera Raspberry Pi: {e}")

    # Camera TESTING
    # ----------------------------------------------------------
    def run_test_camera(self, display_gui):
        if not self.ssh.tx_camera.connection:
            print_status(self.screens[self.current_screen], "Camera Pi not connected!")
            return
        
        print_status(self.screens[self.current_screen], "Starting camera sender...")
        self.ssh.tx_camera.run_test(self.instruments_remote_location_camera, CAMERA)
        
        if self.receiver is None:
            print_status(self.screens[self.current_screen],"Starting camera receiver...")
            self.receiver = CameraReceiver(host="0.0.0.0", port=5000)
            # Start filtered display (if GUI enabled)
            #self.receiver.filter_frame(self.tuner)
            self.receiver.camera_visible = display_gui
            #threading.Thread(target=self.receiver.receive_data, daemon=True).start()
            threading.Thread(target=self.receiver.show_filtered_feed, daemon=True).start()
        else:
            print_status(self.screens[self.current_screen], "Camera receiver already running.")
            print_status(self.screens[self.current_screen], "Toggling camera visibility.")
            self.receiver.camera_visible = display_gui

    # ACCELEROMETER TESTING
    # ----------------------------------------------------------
    def run_test_accelerometer(self):
        if self.ssh.tx_robot.connection:
            threading.Thread(target=self.ssh.tx_robot.run_test, args=(self.instruments_remote_location, ACCELEROMETER)).start()
            #self.ssh.tx_robot.run_test(self.instruments_remote_location, ACCELEROMETER)
        else:
            print_status(self.screens[self.current_screen], "No SSH Connection Established!")

    def run_calibrate_imu(self):
        # Clear old IMU data
        self.imu_array = []
        self.imu_buffer = ""

        if self.ssh.tx_robot.connection:
            # Start accelerometer test
            self.ssh.tx_robot.run_test(self.instruments_remote_location, ACCELEROMETER)

            # Schedule stop after 3 seconds
            self.root.after(3000, self.finish_calibration)
        else:
            print_status(self.screens[self.current_screen], "No SSH Connection Established!")

    def finish_calibration(self):
        # Stop the remote IMU script
        self.ssh.tx_robot.send_command("pkill -f accelerometer.py")

        # Compute average IMU values
        if len(self.imu_array) == 0:
            print_status(self.screens[self.current_screen], "No IMU data collected!")
            return

        # Average each column
        imu_np = np.array(self.imu_array)
        avg = np.mean(imu_np, axis=0)
        avg = np.round(avg, 2)
        print_status(self.screens[self.current_screen], f"IMU AVERAGE: {avg}")

        # TODO: compute real calibration angles from avg
        angles = [avg[0], avg[1], avg[2]]

        write_imu_data(angles, self.id)

        print_status(self.screens[self.current_screen], "Calibrate IMU Complete!")
        print_status(self.screens[self.current_screen], "Be sure to click Install Firmware to apply changes!!!")

    # AI TESTS
    # ----------------------------------------------------------
    def save_images(self, camera_buffer, hsv, green_array, white_array):
        # Save raw image
        cv2.imwrite("data/_01_raw_img.png", camera_buffer)
        cv2.imwrite("data/_02_hsv_raw.png", hsv)

        # Convert mask to BGR so we can draw colored lines
        green_mask_bgr = cv2.cvtColor(green_array, cv2.COLOR_GRAY2BGR)
        white_mask_bgr = cv2.cvtColor(white_array, cv2.COLOR_GRAY2BGR)

        # Draw red lines above and below row 360
        row = 320
        cv2.line(green_mask_bgr, (0, row - 2), (green_mask_bgr.shape[1], row - 2), (0, 0, 255), 2)
        cv2.line(green_mask_bgr, (0, row + 2), (green_mask_bgr.shape[1], row + 2), (0, 0, 255), 2)

        row = 500
        cv2.line(white_mask_bgr, (0, row - 2), (green_mask_bgr.shape[1], row - 2), (0, 0, 255), 2)
        cv2.line(white_mask_bgr, (0, row + 2), (green_mask_bgr.shape[1], row + 2), (0, 0, 255), 2)

        row = 600
        cv2.line(white_mask_bgr, (0, row - 2), (green_mask_bgr.shape[1], row - 2), (0, 0, 255), 2)
        cv2.line(white_mask_bgr, (0, row + 2), (green_mask_bgr.shape[1], row + 2), (0, 0, 255), 2)

        # Draw vertical lines to create 8 sections
        height, width = green_mask_bgr.shape[:2]
        num_sections = 8
        section_width = width // num_sections

        for i in range(1, num_sections):
            x = i * section_width
            cv2.line(green_mask_bgr, (x, 0), (x, height), (0, 0, 255), 2)

        # Save the annotated mask
        cv2.imwrite("data/_03_ball_mask_with_lines.png", green_mask_bgr)

        # Draw vertical lines to create 8 sections
        height, width = white_mask_bgr.shape[:2]
        num_sections = 8
        section_width = width // num_sections

        for i in range(1, num_sections):
            x = i * section_width
            cv2.line(white_mask_bgr, (x, 0), (x, height), (0, 0, 255), 2)

        # Save the annotated mask
        cv2.imwrite("data/_04_wall_mask_with_lines.png", white_mask_bgr)

        # Resize all images to the same size
        target_w = 640
        target_h = 360

        raw_resized   = cv2.resize(camera_buffer, (target_w, target_h))
        hsv_resized   = cv2.resize(hsv, (target_w, target_h))
        green_resized = cv2.resize(green_mask_bgr, (target_w, target_h))
        white_resized = cv2.resize(white_mask_bgr, (target_w, target_h))

        # Row 1: raw + hsv
        top_row = cv2.hconcat([raw_resized, hsv_resized])

        # Row 2: green mask + white mask
        bottom_row = cv2.hconcat([green_resized, white_resized])

        # Full 2×2 grid
        combined = cv2.vconcat([top_row, bottom_row])

        # Save final combined image
        cv2.imwrite("data/_00_combined.png", combined)


    def get_state_variables(self, camera_buffer): 
        state = []
 
        # Convert to HSV
        hsv = cv2.cvtColor(camera_buffer, cv2.COLOR_BGR2HSV)
    
        # Create mask
        green_pixel_array = cv2.inRange(hsv, self.agent.green_ball_min_hsv, self.agent.green_ball_max_hsv)
        wall_detect_array = cv2.inRange(hsv, self.agent.wall_min_hsv, self.agent.wall_max_hsv)

        # Save images
        self.save_images(camera_buffer, hsv, green_pixel_array, wall_detect_array)

        green_pixel_array = (green_pixel_array > 0).astype(int)
        wall_detect_array = (wall_detect_array > 0).astype(int)

        ball_state = self.agent.convertArraytoSmallerSegments(green_pixel_array[320].tolist())  
        wall_detect_state = self.agent.convertArraytoSmallerSegments(wall_detect_array[500].tolist())
        wall_state = self.agent.convertArraytoSmallerSegments(wall_detect_array[600].tolist())  

        for pixel in ball_state:  # 0 - 7 idx
            state.append(pixel)

        for pixel in wall_detect_state: #8 - 15 idx
            state.append(pixel)

        for pixel in wall_state:  # 16 - 23 idx
            state.append(pixel)

        if self.last_ai_button_pressed == "walk_forward":
            self.last_left_leg_direction = 2
            self.last_right_leg_direction = 2
        elif self.last_ai_button_pressed == "turn_right":
            self.last_left_leg_direction = 2
            self.last_right_leg_direction = -2
        elif self.last_ai_button_pressed == "turn_left":
            self.last_left_leg_direction = -2
            self.last_right_leg_direction = 2
        elif self.last_ai_button_pressed == "stand":
            self.last_left_leg_direction = 0
            self.last_right_leg_direction = 0

        state.append(self.last_left_leg_direction) # 24 idx
        state.append(self.last_right_leg_direction) # 25 idx

        state.append(0)
        state.append(0)

        return state
    
    def get_state_variables_size(self):
        state = []
        state = self.get_state_variables()

        return len(state)
    
    def run_calibrate_hsv(self, simulate):
        calibrate_is_running = True

        print_status(self.screens[self.current_screen], "Starting HSV...")
        try:
            self.run_test_camera(True)
        except Exception as e:
            print_status(self.screens[self.current_screen], f"Error starting camera for Calibrate HSV: {e}")
            return
        
    def run_ai_test(self):
        ai_is_running = True
        state = [0] * 28  # Initialize state with the correct size (24 image segments + 2 leg direction indicators)

        print_status(self.screens[self.current_screen], "Starting AI Test...")
        try:
            self.run_test_camera(False)
        except Exception as e:
            print_status(self.screens[self.current_screen], f"Error starting camera for AI test: {e}")
            return
        
        self.agent = Find_Ball(28) 

        #if USE_DETERMINISTIC_POLICY:
        self.agent.epsilon = 0

        # Load trained model
        loaded = self.agent.model.load("model.pth")
        print_status(self.screens[self.current_screen], f"Model loaded: {loaded}")   

        speed = 90
        num_steps = 4
        step_length = 1

        # Run ssh command to start manual control of robot
        self.robot = None
        self.ssh.tx_robot.run_manual_control(self.firmware_remote_location, 0)
                
        self.manual_control_started = True
 
        movement = build_stand_still_array(WALKING_HEIGHT)
        for step in movement:
            self.last_all_leg_angles = self.send_leg_commands(step)
            user_response = input("Press any key to continue to the next step, or type 'exit' to stop the AI test: ")

        while ai_is_running:
            if self.receiver.received_data_frame is None:
                print_status(self.screens[self.current_screen], "Waiting for camera data...")
                time.sleep(0.5) 
                continue

            frame = self.receiver.received_data_frame
            
            #self.receiver.show_new_frame("Full Frame",frame)
            #mask = self.agent.getBallFilteredFrame(frame)
            #self.receiver.show_new_frame("Ball Frame", mask)

            #mask2 = self.agent.getWallFilteredFrame(frame)
            #self.receiver.show_new_frame("Wall Frame", mask2)

            state = self.get_state_variables(frame)
            print_status(self.screens[self.current_screen], f"Current state: {state}")

            # 2. Predict next move (no training)
            move = self.agent.predictMove(state)

            # 3. Convert move to robot command + evaluate game status
            button, alive, score, reward = self.agent.getGameData(move, state)
            self.last_ai_button_pressed = button

            # 4. Send action to robot
            if button == "walk_forward":
                movement = build_walk_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    user_response = input("Press any key to continue to the next step, or type 'exit' to stop the AI test: ")
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "turn_right":
                movement = build_turn_right_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "turn_left":
                movement = build_turn_left_array(FORWARD, WALKING_HEIGHT, step_length, num_steps, speed)
                for step in movement:
                    self.last_all_body_angles = self.send_body_commands(step)

            elif button == "stand":
                movement = build_stand_still_array(WALKING_HEIGHT)
                for step in movement:
                    self.send_leg_commands(step)
                    #self.last_all_body_angles = self.send_body_commands(step)

            elif button == "exit":
                ai_is_running = False

            user_response = input("Press any key to continue to the next step, or type 'exit' to stop the AI test: ")

            if user_response == "exit":
                ai_is_running = False

            # 5. Handle episode termination
            # TODO May not need this
            if not alive:
                print("\n--- EPISODE ENDED ---")
                print("Cause of death:", self.agent.determineCauseOfDeath())
                print("Final score:", score)
                print("----------------------\n")

                self.agent.resetGame()
                time.sleep(0.5)  # small pause before restarting
        
    # ----------------------------------------------------------
    # SERVO COMMAND SENDER
    # ----------------------------------------------------------
    def send_leg_commands(self, all_leg_angles):
        try:
            # Simulation mode
            if self.simulate:
                self.robot.set_all_angles(all_leg_angles)
                self.robot.update()
                return all_leg_angles

            # Real robot mode
            for k in range(NUMBER_OF_LEG_SERVOS):
                if self.last_all_leg_angles[k] != all_leg_angles[k]:
                    cmd = f"{ALL_LEG_NAMES[k]}{int(all_leg_angles[k])}\n"
                    #cmd = f"{ALL_LEG_NAMES[k]}{all_leg_angles[k]}\n"
                    self.ssh.tx_robot.send_user_input(cmd)

            #self.print_response(self.screens[self.current_screen])

            return all_leg_angles

        except Exception as e:
            print("Sending command error:", e)
            return self.last_all_leg_angles

    def send_head_commands(self, head_angles):
        try:
            # Simulation mode
            if self.simulate:
                self.robot.head.set_head_angles(head_angles)
                self.robot.update()
                return head_angles

            # Real robot mode
            for k in range(len(head_angles)):
                if self.last_all_head_angles[k] != head_angles[k]:
                    cmd = f"{ALL_HEAD_NAMES[k]}{int(head_angles[k])}\n"
                    self.ssh.tx_robot.send_user_input(cmd)

            #self.print_response(self.screens[self.current_screen])

            return head_angles

        except Exception as e:
            print_status(self.screens[self.current_screen], f"Sending head command error: {e}")
            return head_angles
        
    def send_body_commands(self, all_body_angles):
        #print("Attempting to send body commands:", all_body_angles)
        try:
            if len(all_body_angles) == NUMBER_OF_ALL_SERVOS:
                left_leg_angles = all_body_angles[:6]
                right_leg_angles = all_body_angles[6:12]
                left_arm_angles = all_body_angles[12:15]
                right_arm_angles = all_body_angles[15:18]
                body_angles = left_leg_angles + left_arm_angles + right_leg_angles + right_arm_angles
                robot_angles = all_body_angles
            elif len(all_body_angles) == NUMBER_OF_BODY_SERVOS:
                body_angles = all_body_angles
                left_leg_angles = all_body_angles[:6]
                left_arm_angles = all_body_angles[6:9]
                right_leg_angles = all_body_angles[9:15]
                right_arm_angles = all_body_angles[15:18]
                robot_angles = (
                    left_leg_angles
                    + right_leg_angles
                    + left_arm_angles
                    + right_arm_angles
                    + [90, 90]
                )
            else:
                raise ValueError(
                    "Expected {} body angles or {} total joint angles; got {}.".format(
                        NUMBER_OF_BODY_SERVOS, NUMBER_OF_ALL_SERVOS, len(all_body_angles)
                    )
                )

            # Simulation mode
            if self.simulate:
                self.robot.set_all_angles(robot_angles)
                self.robot.update()
                return body_angles

            # Real robot mode
            for k in range(NUMBER_OF_BODY_SERVOS):
                if self.last_all_body_angles[k] != body_angles[k]:
                    cmd = f"{ALL_BODY_NAMES[k]}{int(body_angles[k])}\n"
                    #cmd = f"{ALL_BODY_NAMES[k]}{all_body_angles[k]}\n"
                    self.ssh.tx_robot.send_user_input(cmd)
                    #print("Sent body command:", cmd)

            #self.print_response(self.screens[self.current_screen])

            return body_angles

        except Exception as e:
            print("Sending body command error:", e)
            #print(f"Last angles: {self.last_all_body_angles}")
            #print(f"Attempted angles: {all_body_angles}")
            return self.last_all_body_angles
        
    def send_special_command(self, cmd):
        try:
            if self.simulate:
                pass
            
            self.ssh.tx_robot.send_user_input(cmd)

            #self.print_response(self.screens[self.current_screen])

        except Exception as e:
            print_status(self.screens[self.current_screen], f"Sending head command error: {e}")
        
    def send_pwm_leg_commands(self, all_pwm_settings, all_leg_angles):
        try:
            # Simulation mode
            if self.simulate:
                self.robot.set_all_angles(all_leg_angles + [90] * 8)
                self.robot.update()
                return all_leg_angles

            # Real robot mode
            previous_pwm_settings = self.last_all_pwm_settings
            all_sent = True
            for k in range(NUMBER_OF_LEG_SERVOS):
                settings = tuple(all_pwm_settings[k])
                settings_changed = (
                    previous_pwm_settings is None
                    or previous_pwm_settings[k] != settings
                )
                if settings_changed or self.last_all_leg_angles[k] != all_leg_angles[k]:
                    cmd = f"pwm{ALL_LEG_NAMES[k]}x{all_pwm_settings[k][0]}x{all_pwm_settings[k][1]}x{int(all_leg_angles[k])}\n"
                    if not self.ssh.tx_robot.send_user_input(cmd):
                        all_sent = False

            if all_sent:
                self.last_all_pwm_settings = [
                    tuple(settings) for settings in all_pwm_settings
                ]
                return all_leg_angles

            return self.last_all_leg_angles

        except Exception as e:
            print_status(self.screens[self.current_screen], f"Sending head command error: {e}")
            return self.last_all_leg_angles

    # ----------------------------------------------------------
    # IMU Readback
    # ----------------------------------------------------------
    def get_imu_data_readback(self, current_screen, response):
        if response[:3] == "IMU":
            try:
                self.imu_values = self.handle_imu_stream(current_screen, response)
                self.imu_array.append(self.imu_values)
                print_status(current_screen, f"{self.imu_values}")
            except Exception as e:
                print_status(current_screen, f"Error in parsing: {e}")

            return True
        else:
            return False
        
    def handle_imu_stream(self, current_screen, response):
        # Append new data to buffer
        self.imu_buffer += response

        # Split into lines
        lines = self.imu_buffer.split("\n")

        # Keep the last partial line in the buffer
        self.imu_buffer = lines[-1]

        # Process all complete lines
        for line in lines[:-1]:
            clean = line.strip()

            if clean.startswith("IMU:"):
                try:
                    # Remove prefix
                    clean = clean.replace("IMU:", "").strip()
                    parts = [p.strip() for p in clean.split(",")]
                    values = [float(p) for p in parts]

                    return values

                except Exception as e:
                    print_status(current_screen, f"Error in parsing: {e}")

    # ----------------------------------------------------------
    # HANDLE NONE VALUES IN IK
    # ----------------------------------------------------------
    def check_is_none(self, angles, last_angles, leg):
        if angles is None:
            angles = [90] * 6
            for k in range(6):
                if leg == "right":
                    angles[k] = last_angles[k+6]
                else:
                    angles[k] = last_angles[k]
        return angles

    # ---------------------------------------------------------- 
    # Print Entry Point
    # ----------------------------------------------------------
    def print_response(self, current_screen):
        if self.ssh.tx_robot.connection:
                response = self.ssh.tx_robot.receive_response()
                if response:
                    self.get_imu_data_readback(current_screen, response)
                    print_status(current_screen, response.rstrip())
# ----------------------------------------------------------
# ENTRY POINT
# ----------------------------------------------------------
if __name__ == "__main__":
    api = RobotControllerAPI()
    api.run()
