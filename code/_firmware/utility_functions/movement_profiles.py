import os
import sys
import ast
import re
import numpy as np

firmware_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, firmware_dir)
sys.path.insert(0, os.path.dirname(__file__))

from firmware_globals import BACKWARD, FORWARD, LEFT, RIGHT, TRANSITION
from .kinematics_pi import compute_inverse_leg_kinematics
from .settings_parser import load_robot_settings
from .username_id import get_robot_id_from_username

try:
    from globals import ID
except ModuleNotFoundError as error:
    if error.name != "globals":
        raise
    ID = get_robot_id_from_username()

if ID is None:
    raise RuntimeError("Could not determine robot ID for movement profile settings.")

settings = load_robot_settings(ID)

WALKING_HEIGHT = settings["WALKING_HEIGHT"]
FOOT_X_CENTER = settings["FOOT_X_CENTER"]
FOOT_Y_SWING = settings["FOOT_Y_SWING"]
FOOT_Y_PUSH = settings["FOOT_Y_PUSH"]
STEP_HEIGHT = settings["STEP_HEIGHT"]

STANDING_POS = [FOOT_X_CENTER, -0.5, WALKING_HEIGHT, FOOT_X_CENTER, 0.5, WALKING_HEIGHT]

def convert_speed_to_frames(speed):
    min_frames = 5
    max_frames = 60
    return int(max_frames - (speed / 100) * (max_frames - min_frames))

def build_swing_phase(direction, center_x, height, step_length, speed, leg):
    
    angles = []
    step_height = 3.0

    if leg == "left":
        y = -FOOT_Y_SWING
        #print("Left Leg Swing")
    else:
       y = FOOT_Y_SWING
       #print("Right Leg Swing")

    # half circle equation z = sqrt(r^2 - x^2)
    print("Swing Step X Pos....")
    for t in np.linspace(np.pi, 0, convert_speed_to_frames(speed)):
        x = direction * step_length * np.cos(t) + center_x
        z = step_height * np.sin(t) + height

        #print(x, z)
        leg_angles = list(compute_inverse_leg_kinematics(x, y, z, leg))
        if leg == "left":
            arm_angles = list([105, 90, 90]) # backward
            #arm_angles = list([90, 90, 90]) 
        else:
            arm_angles = list([75, 90, 90]) # backward
            #arm_angles = list([90, 90, 90])  

        angles.append(leg_angles + arm_angles)

    return angles

def build_push_phase(direction, center_x, height, step_length, speed, leg):
    
    angles = []

    
    if leg == "left":
        y = FOOT_Y_PUSH
        #print("Left Leg Push")
    else:
        y = -FOOT_Y_PUSH
        #print("Right Leg Push")

    print("Back Step X Pos....")
    #Straight line from end of half circle to back
    for t in np.linspace(step_length, -step_length, convert_speed_to_frames(speed)):
        x = direction * t + center_x
        z = height

        #print(x, z)
        leg_angles = list(compute_inverse_leg_kinematics(x, y, z, leg))
        if leg == "left":
            arm_angles = list([80, 90, 90]) # forward
            #arm_angles = list([90, 90, 90]) 
        else:
            arm_angles = list([100, 90, 90]) # forward 
            #arm_angles = list([90, 90, 90]) 

        angles.append(leg_angles + arm_angles)

    return angles

def build_lean_phase(direction, center_x, height, speed, leg):
    print("Building lean phase for leg: ", leg, " with direction: ", direction)
    angles = []
    if direction == LEFT and leg == "left":
        y_start = 0
        y_end = -FOOT_Y_SWING
    elif direction == LEFT and leg == "right":
        y_start = 0
        y_end = -FOOT_Y_PUSH

    elif direction == TRANSITION and leg == "left":
        y_start = -FOOT_Y_SWING
        y_end = FOOT_Y_PUSH
    elif direction == TRANSITION and leg == "right":    
        y_start = -FOOT_Y_PUSH
        y_end = FOOT_Y_SWING

    elif direction == RIGHT and leg == "left":
        y_start = FOOT_Y_PUSH
        y_end = 0
    elif direction == RIGHT and leg == "right":
        y_start = FOOT_Y_SWING
        y_end = 0  

    else:
        y_start = 0
        y_end = 0

    print(y_start, y_end)

    for t in np.linspace(y_start, y_end, convert_speed_to_frames(speed)):
        y = t
        z = height

        # print(y)
        leg_angles = list(compute_inverse_leg_kinematics(center_x, y, z, leg))
        arm_angles = list([90, 90, 90]) # keep arms neutral during lean

        angles.append(leg_angles + arm_angles)

    return angles

def combine_joint_angles(left_angles, right_angles):
    return (
        left_angles[:6]
        + right_angles[:6]
        + left_angles[6:9]
        + right_angles[6:9]
        + [90, 90]
    )

def append_standing_transition(movement, speed):
    if not movement:
        return movement

    standing_pose = build_stand_still_array(WALKING_HEIGHT)[0]
    start_pose = movement[-1]
    frame_count = max(2, convert_speed_to_frames(speed))

    for frame in range(1, frame_count + 1):
        if frame == frame_count:
            movement.append(standing_pose.copy())
            continue

        fraction = frame / frame_count
        movement.append([
            start + (target - start) * fraction
            for start, target in zip(start_pose, standing_pose)
        ])

    return movement

# TODO each function will return nth dim array of angle arrays 
def build_walk_array(direction, height, step_length, num_steps, speed):
    if direction == FORWARD:
        forward_foot_position = FOOT_X_CENTER + step_length
        backward_foot_position = FOOT_X_CENTER - step_length
    else:
        forward_foot_position = FOOT_X_CENTER - step_length
        backward_foot_position = FOOT_X_CENTER + step_length

    lean_left_left = build_lean_phase(LEFT, backward_foot_position, height, speed, "left")
    lean_left_right = build_lean_phase(LEFT, forward_foot_position, height, speed, "right")
    combined_lean_left = [combine_joint_angles(left, right) for left, right in zip(lean_left_left, lean_left_right)]
    
    swing_phase_left = build_swing_phase(direction, FOOT_X_CENTER, height+1, step_length, speed, "left")
    swing_phase_right = build_push_phase(direction, FOOT_X_CENTER, height, step_length, speed, "right")
    combined_swing_phases = [combine_joint_angles(left, right) for left, right in zip(swing_phase_left, swing_phase_right)]
    
    transition_phase_left = build_lean_phase(TRANSITION, forward_foot_position, height, speed, "left")
    transition_phase_right = build_lean_phase(TRANSITION, backward_foot_position, height, speed, "right")
    combined_transition_phases = [combine_joint_angles(left, right) for left, right in zip(transition_phase_left, transition_phase_right)]

    step_back_phase_left = build_push_phase(direction, FOOT_X_CENTER, height, step_length, speed, "left")
    step_back_phase_right = build_swing_phase(direction, FOOT_X_CENTER, height+1, step_length, speed, "right")
    combined_step_phase = [combine_joint_angles(left, right) for left, right in zip(step_back_phase_left, step_back_phase_right)]

    lean_right_left = build_lean_phase(RIGHT, backward_foot_position, height, speed, "left")
    lean_right_right = build_lean_phase(RIGHT, forward_foot_position, height, speed, "right")
    combined_lean_right = [combine_joint_angles(left, right) for left, right in zip(lean_right_left, lean_right_right)]

    #single_step = combined_swing_phases + combined_step_phase
    single_step = combined_lean_left + combined_swing_phases + combined_transition_phases + combined_step_phase + combined_lean_right

    movement_array = []
    for k in range(num_steps):
        movement_array += single_step

    return append_standing_transition(movement_array, speed)

def build_turn_right_array(direction, height, step_length, num_steps, speed):
    lean_left_left = build_lean_phase(LEFT, FOOT_X_CENTER-step_length/2, height, speed, "left")
    lean_left_right = build_lean_phase(LEFT, FOOT_X_CENTER+step_length*1.5, height, speed, "right")
    combined_lean_left = [combine_joint_angles(left, right) for left, right in zip(lean_left_left, lean_left_right)]
    
    swing_phase_left = build_swing_phase(direction, FOOT_X_CENTER, height, step_length/2, speed, "left")
    swing_phase_right = build_push_phase(direction, FOOT_X_CENTER, height, step_length*1.5, speed, "right")
    combined_swing_phases = [combine_joint_angles(left, right) for left, right in zip(swing_phase_left, swing_phase_right)]
    
    transition_phase_left = build_lean_phase(TRANSITION, FOOT_X_CENTER+step_length/2, height, speed, "left")
    transition_phase_right = build_lean_phase(TRANSITION, FOOT_X_CENTER-step_length*1.5, height, speed, "right")
    combined_transition_phases = [combine_joint_angles(left, right) for left, right in zip(transition_phase_left, transition_phase_right)]

    step_back_phase_left = build_push_phase(direction, FOOT_X_CENTER, height, step_length/2, speed, "left")
    step_back_phase_right = build_swing_phase(direction, FOOT_X_CENTER, height, step_length*1.5, speed, "right")
    combined_step_phase = [combine_joint_angles(left, right) for left, right in zip(step_back_phase_left, step_back_phase_right)]

    lean_right_left = build_lean_phase(RIGHT, FOOT_X_CENTER-step_length/2, height, speed, "left")
    lean_right_right = build_lean_phase(RIGHT, FOOT_X_CENTER+step_length*1.5, height, speed, "right")
    combined_lean_right = [combine_joint_angles(left, right) for left, right in zip(lean_right_left, lean_right_right)]

    #single_step = combined_swing_phases + combined_step_phase
    single_step = combined_lean_left + combined_swing_phases + combined_transition_phases + combined_step_phase + combined_lean_right

    movement_array = []
    for k in range(num_steps):
        movement_array += single_step

    return append_standing_transition(movement_array, speed)

def build_turn_left_array(direction, height, step_length, num_steps, speed):
    lean_left_left = build_lean_phase(LEFT, FOOT_X_CENTER-step_length*1.5, height, speed, "left")
    lean_left_right = build_lean_phase(LEFT, FOOT_X_CENTER+step_length/2, height, speed, "right")
    combined_lean_left = [combine_joint_angles(left, right) for left, right in zip(lean_left_left, lean_left_right)]
    
    swing_phase_left = build_swing_phase(direction, FOOT_X_CENTER, height, step_length*1.5, speed, "left")
    swing_phase_right = build_push_phase(direction, FOOT_X_CENTER, height, step_length/2, speed, "right")
    combined_swing_phases = [combine_joint_angles(left, right) for left, right in zip(swing_phase_left, swing_phase_right)]
    
    transition_phase_left = build_lean_phase(TRANSITION, FOOT_X_CENTER+step_length*1.5, height, speed, "left")
    transition_phase_right = build_lean_phase(TRANSITION, FOOT_X_CENTER-step_length/2, height, speed, "right")
    combined_transition_phases = [combine_joint_angles(left, right) for left, right in zip(transition_phase_left, transition_phase_right)]

    step_back_phase_left = build_push_phase(direction, FOOT_X_CENTER, height, step_length*1.5, speed, "left")
    step_back_phase_right = build_swing_phase(direction, FOOT_X_CENTER, height, step_length/2, speed, "right")
    combined_step_phase = [combine_joint_angles(left, right) for left, right in zip(step_back_phase_left, step_back_phase_right)]

    lean_right_left = build_lean_phase(RIGHT, FOOT_X_CENTER-step_length, height, speed, "left")
    lean_right_right = build_lean_phase(RIGHT, FOOT_X_CENTER+step_length/2, height, speed, "right")
    combined_lean_right = [combine_joint_angles(left, right) for left, right in zip(lean_right_left, lean_right_right)]

    #single_step = combined_swing_phases + combined_step_phase
    single_step = combined_lean_left + combined_swing_phases + combined_transition_phases + combined_step_phase + combined_lean_right

    movement_array = []
    for k in range(num_steps):
        movement_array += single_step

    return append_standing_transition(movement_array, speed)

def build_strife_left_array(height, num_steps):
    pass

def build_strife_right_array(height, num_steps):
    pass

def build_stand_still_array(height):
    all_angles = []
    standing = STANDING_POS

    print("Standing Left X Y Z Pos: ", standing[0], standing[1], standing[2])
    print("Standing Right X Y Z Pos: ", standing[3], standing[4], standing[5])

    left_leg_angles = list(compute_inverse_leg_kinematics(standing[0], standing[1], standing[2], "left"))
    right_leg_angles = list(compute_inverse_leg_kinematics(standing[3], standing[4], standing[5], "right"))

    #left_arm_angles = list([90, 90, 90])
    #right_arm_angles = list([90, 90, 90])

    #all_angles = [left_leg_angles + left_arm_angles + right_leg_angles + right_arm_angles]
    all_angles = [left_leg_angles + right_leg_angles + [90] * 8]
    #print("Standing Left Leg Angles: ", left_leg_angles)
    #print("Standing Right Leg Angles: ", right_leg_angles)
    return all_angles

def load_positions_from_ini(file_path):
    return [
        keyframe["angles"]
        for keyframe in load_custom_profile_from_ini(file_path)
    ]

def load_custom_profile_from_ini(file_path, default_move_time=1.5):
    """
    Reads keyframes from a profile; legacy position lines use default timing.
    """
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return []

    keyframes = []

    with open(file_path, "r") as f:
        for line in f:
            line = line.strip()
            if not line.startswith("Position"):
                continue

            try:
                position_text, *timing_fields = line.split("|")
                raw_angles = position_text.split(":", 1)[1].strip()
                angles = ast.literal_eval(raw_angles)
                if (
                    not isinstance(angles, list)
                    or len(angles) != 12
                    or not all(
                        isinstance(angle, (int, float)) and np.isfinite(angle)
                        for angle in angles
                    )
                ):
                    raise ValueError("Position must contain 12 finite numeric angles.")

                timing = {"move": float(default_move_time), "hold": 0.0}
                for field in timing_fields:
                    match = re.match(
                        r"\s*(Move|Hold)\s*:\s*([0-9]*\.?[0-9]+)\s*$",
                        field,
                        re.IGNORECASE
                    )
                    if not match:
                        raise ValueError("Invalid keyframe timing: {}".format(field))
                    value = float(match.group(2))
                    name = match.group(1).lower()
                    maximum = 30.0 if name == "move" else 60.0
                    if value > maximum:
                        raise ValueError("{} time must be at most {} seconds.".format(name, maximum))
                    timing[name] = value

                keyframes.append({
                    "angles": [float(angle) for angle in angles],
                    "move_time": timing["move"],
                    "hold_time": timing["hold"]
                })
            except (IndexError, SyntaxError, TypeError, ValueError) as error:
                print("Error parsing profile line {!r}: {}".format(line, error))

    return keyframes

def build_custom_profile_from_positions(positions, transition_time=1.5):
    """
    Interpolate each transition between 12-angle leg poses over transition_time seconds.
    """
    if not positions:
        print("No positions provided.")
        return []

    if not 0.2 <= float(transition_time) <= 4.0:
        raise ValueError("Transition time must be between 0.2 and 4 seconds.")

    movement_profile = []
    frames = max(2, int(round(float(transition_time) * 20)))
    prev = [float(angle) for angle in positions[0]]
    movement_profile.append(prev)

    # Interpolate between each pair of positions
    for next_pos in positions[1:]:
        if len(next_pos) != 12:
            raise ValueError("Each custom profile position must contain 12 leg angles.")

        target = [float(angle) for angle in next_pos]
        for t in np.linspace(0, 1, frames + 1)[1:]:
            movement_profile.append([
                round(start + (end - start) * t, 2)
                for start, end in zip(prev, target)
            ])
        prev = target

    return movement_profile

if __name__ == "__main__":
    direction = 1 # forward
    start_x = -1
    height = 12
    step_size = 3

    swing_angles = build_swing_phase(direction, start_x, height, step_size, "left")
    back_step_angles = build_push_phase(direction, start_x, height, step_size, "left")
    print("Swing Angles: ", swing_angles)
    print("")
    print("Back Step Angles: ", back_step_angles)
    print("")
    test_angles = swing_angles + back_step_angles
    print(test_angles)