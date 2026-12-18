from robot import *
from instruments.serial_rx_comms import * 
from instruments.ssh_rx_comms import *
from instruments.servo_utility import *
from utility_functions.settings_parser import load_robot_settings
from utility_functions.username_id import get_robot_id_from_username

from utility_functions.movement_profiles import *

running = True
DEBUG_PRINT_STATEMENT = False

def parse_user_input(user_input):
    global joint_map

    joint = user_input[:3]

    angle_str = user_input[3:].strip()
    try:
        angle = float(angle_str)
    except ValueError:
        print("Error in parsing input, setting default angle...")
        angle = 999  # Default fallback if angle is malformed

    servo = joint_map.get(joint, -1)  # -1 if joint not found
    
    if DEBUG_PRINT_STATEMENT:
        print (" ")
        print("User Input: " + user_input)

        print("Servo: " + str(servo))
        print("Angle: " + str(angle))

    return servo, angle

def check_special_cmd(user_input):
    command = user_input[:3]
    print(f"User Input: {user_input}")
    if command == "scy":
        return True
    elif command == "scn":
        return True
    elif command == "wfw":
        return True
    elif command == "wbw":
        return True
    elif command == "wfl":
        return True
    elif command == "wfr":
        return True
    else:
        return False

def parse_special_cmd(user_input):
    if len(user_input) != 8:
        print("Error: Command must be 8 characters (e.g. wfw10599)")
        return None, None, None, None

    command = user_input[:3]
    data = user_input[3:]

    directions = {
        "wfw": 1,
        "wbw": -1,
        "wfr": 2,
        "wfl": 3,
        "std": 0
    }

    if command not in directions:
        print(f"Error: Unknown command '{command}'")
        return None, None, None, None
    elif command == "std":
        return directions[command], 0, 0, 0  # No step length, num_steps, or speed for stand command

    try:
        # First 2 digits = step length * 10
        step_length = int(data[:2]) / 10.0

        # Third digit = number of steps
        num_steps = int(data[2])

        # Last 2 digits = speed
        speed = int(data[3:])

    except ValueError:
        print("Error: Invalid command format.")
        return None, None, None, None

    return directions[command], step_length, num_steps, speed
    
if __name__ == "__main__":
    print("Hello User!")

    try:
        print("Creating Robot Object...")

        robot = Robot(False, False)
        #           lhr, lha, lhe, lk, laa, lae
        #robot.set_all_angles([90,80,60,100,100,70,90,100,120,90,100,100])
        print("Using STDIN for command input...")
        rx_comms = SSH_RX_Comms()  # but modify SSH_RX_Comms to rea
        
    except Exception as e:
        print("FIRMWARE_ERROR: Failed to initialize manual control: {}".format(e), flush=True)
        raise

    robot_id = get_robot_id_from_username()
    settings = load_robot_settings(robot_id)
    
    # Hardcoded soft start angles
    all_angles = settings["SOFT_START_ANGLES"] + settings["SOFT_START_ARM_ANGLES"] + settings["SOFT_START_HEAD_ANGLES"]
    print("Setting soft start angles:", all_angles)
    robot.set_all_angles(all_angles)
    print("FIRMWARE_STATUS: Manual control ready; awaiting commands.", flush=True)

    last_roll = 0.0

    while running:
        if robot.is_steady_camera:
            robot.run_steady_camera()

        user_input = rx_comms.get_user_input()

        if user_input:
            
            is_special_cmd = check_special_cmd(user_input)
            
            if is_special_cmd:
                if user_input == "scy":
                    robot.set_steady_camera(True)
                elif user_input == "scn":
                    robot.set_steady_camera(False)
                else:
                    direction, step_length, num_steps, speed = parse_special_cmd(user_input)

                    if direction is None:
                        print("FIRMWARE_ERROR: Invalid walking command; command ignored.", flush=True)
                        continue

                    # Use onboard kinematics to generate walking movements
                    if direction == 0:
                        movement = build_stand_still_array(WALKING_HEIGHT)
                        for step in movement:
                            robot.set_all_angles(step)
                    elif direction == 2:
                        movement = build_turn_right_array(direction, WALKING_HEIGHT, step_length=step_length, num_steps=num_steps, speed=speed)
                        for step in movement:
                            robot.set_all_angles(step)
                    elif direction == 3:
                        movement = build_turn_left_array(direction, WALKING_HEIGHT, step_length=step_length, num_steps=num_steps, speed=speed)
                        for step in movement:
                            robot.set_all_angles(step)
                    else:
                        movement = build_walk_array(direction, WALKING_HEIGHT, step_length=step_length, num_steps=num_steps, speed=speed)
                        for step in movement:
                            robot.set_all_angles(step)
    
            # Get offboard kinematics to generate walking movements            
            else:
                print(f"User Input {user_input}")
                servo, angle = parse_user_input(user_input)
                
                if servo >= 0 and angle != 999:
                    all_angles[servo] = angle
                    print("Setting servo {} to angle {}".format(servo, angle))
                    #           lhr, lha, lhe, lk, laa, lae
                    robot.set_all_angles(all_angles)
                else:
                    robot.set_all_angles(settings["SOFT_START_ANGLES"])

