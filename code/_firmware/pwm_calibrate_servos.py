from robot import *
from instruments.serial_rx_comms import * 
from instruments.ssh_rx_comms import *
from instruments.servo_utility import *

running = True
DEBUG_PRINT_STATEMENT = False

def parse_user_input(user_input):
    global joint_map

    parts = user_input.strip().split("x")
    if len(parts) != 4 or not parts[0].startswith("pwm"):
        raise ValueError("Expected pwm<joint>x<min>x<max>x<angle>")

    joint = parts[0][3:]
    servo = joint_map.get(joint, -1)
    if servo < 0 or servo >= 12:
        raise ValueError("Unknown leg servo: {}".format(joint))

    try:
        pwm_min = int(parts[1])
        pwm_max = int(parts[2])
        angle = float(parts[3])
    except ValueError as exc:
        raise ValueError("PWM limits and angle must be numeric") from exc

    if pwm_min <= 0 or pwm_max <= pwm_min:
        raise ValueError("PWM limits must be positive and max must exceed min")
    if not 0 <= angle <= 180:
        raise ValueError("Angle must be between 0 and 180 degrees")
    
    if DEBUG_PRINT_STATEMENT:
        print (" ")
        print("User Input: " + user_input)
    
        print("Servo: " + str(servo))
        print("PWM Min: " + str(pwm_min))
        print("PWM Max: " + str(pwm_max))
        print("Angle: " + str(angle))

    return servo, pwm_min, pwm_max, angle

if __name__ == "__main__":
    print("Hello User!")

    try:
        print("Creating Robot Object...")
        robot = Robot(True, False)
        print("True")

        #           lhr, lha, lhe, lk, laa, lae
        #robot.set_all_angles([90,80,60,100,100,70,90,100,120,90,100,100])
        print("Using STDIN for command input...")
        rx_comms = SSH_RX_Comms()  # but modify SSH_RX_Comms to rea
        
    except Exception as e:
        print(e)

    # Hardcoded soft start angles
    all_angles = N90_DEGREE_START_ANGLES
    robot.set_all_angles(N90_DEGREE_START_ANGLES)

    while running:
        user_input = rx_comms.get_user_input()
        if user_input:
            try:
                servo, pwm_min, pwm_max, angle = parse_user_input(user_input)
            except ValueError as exc:
                print("Ignoring invalid PWM calibration command: {}".format(exc))
                continue

            all_angles[servo] = angle
            robot.set_pwm_settings(servo, pwm_min, pwm_max)
            robot.set_all_angles(all_angles)
