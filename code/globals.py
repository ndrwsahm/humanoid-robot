import os
import configparser

# PUT GLOBAL ID HERE ====================
ID = 39
# ====================================

# Load configuration file
main_folder = os.path.dirname(__file__)
filename = "configuration.ini"
configuration_folder = os.path.join(main_folder, 'configurations')
id_folder = os.path.join(configuration_folder, str(ID))
full_file_path = os.path.join(id_folder, filename)

config = configparser.ConfigParser()
config.read(full_file_path)

# Set global variables from configuration file
FOOT_X_CENTER = config.getfloat("HUMANOID_VARS", "foot_x_center")
FOOT_Y_SWING = config.getfloat("HUMANOID_VARS", "foot_y_swing")
FOOT_Y_PUSH = config.getfloat("HUMANOID_VARS", "foot_y_push")

WALKING_HEIGHT = config.getfloat("HUMANOID_VARS", "walking_height")

DEFAULT_SPEED = config.getfloat("HUMANOID_VARS", "speed")
DEFAULT_STEP_LENGTH = config.getfloat("HUMANOID_VARS", "step_length")

# Global variables
ACCELEROMETER = 'accelerometer'
CAMERA = 'camera_sender'

BAUDRATE = 115200
COM_PORT = "COM8"

GUI_WIDTH = 1500
GUI_HEIGHT = 750

NUMBER_OF_ARM_SERVOS = 6
NUMBER_OF_LEG_SERVOS = 12
NUMBER_OF_HEAD_SERVOS = 2
NUMBER_OF_BODY_SERVOS = NUMBER_OF_LEG_SERVOS + NUMBER_OF_ARM_SERVOS 
NUMBER_OF_ALL_SERVOS = NUMBER_OF_BODY_SERVOS + NUMBER_OF_HEAD_SERVOS

LEFT = 1
TRANSITION = 0
RIGHT = -1
STANDING = 2

# Head Indexes
HYA_IDX = 0
HRO_IDX = 1

# Arm Indexes
LSR_IDX = 0
LSA_IDX = 1
LE_IDX = 2

RSR_IDX = 3
RSA_IDX = 4
RE_IDX = 5

# Leg Indexes
LHR_IDX = 0
LHA_IDX = 1
LHE_IDX = 2
LK_IDX = 3
LAA_IDX = 4
LAE_IDX = 5

RHR_IDX = 6
RHA_IDX = 7
RHE_IDX = 8
RK_IDX = 9
RAA_IDX = 10
RAE_IDX = 11

LEFT_FOOT_X = 0
LEFT_FOOT_Y = 1
LEFT_FOOT_Z = 2

RIGHT_FOOT_X = 3
RIGHT_FOOT_Y = 4
RIGHT_FOOT_Z = 5

SHIFT_WEIGTH_MIN = -7
SHIFT_WEIGTH_MAX = 7
SHIFT_HEIGTH_MIN = -25
SHIFT_HEIGTH_MAX = -4
SHIFT_FORWARD_MIN = -10
SHIFT_FORWARD_MAX = 10

FOOT_X_MIN = -10
FOOT_X_MAX = 10
FOOT_Y_MIN = SHIFT_WEIGTH_MIN
FOOT_Y_MAX = SHIFT_WEIGTH_MAX
FOOT_Z_MIN = SHIFT_HEIGTH_MIN
FOOT_Z_MAX = SHIFT_HEIGTH_MAX

ALL_HEAD_NAMES = ["hya", "hro"]
ALL_HEAD = [HYA_IDX, HRO_IDX]

ALL_ARM_NAMES = ["lsr", "lsa", "lee", "rsr", "rsa", "ree"]
ALL_ARMS = [LSR_IDX, LSA_IDX, LE_IDX, RSR_IDX, RSA_IDX, RE_IDX]

ALL_LEG_NAMES = ["lhr", "lha", "lhe", "lkk", "laa", "lae", "rhr", "rha", "rhe", "rkk", "raa", "rae"]
ALL_LEGS = [LHR_IDX, LHA_IDX, LHE_IDX, LK_IDX, LAA_IDX, LAE_IDX, RHR_IDX, RHA_IDX, RHE_IDX, RK_IDX, RAA_IDX, RAE_IDX]
ALL_POS = [LEFT_FOOT_X, LEFT_FOOT_Y, LEFT_FOOT_Z, RIGHT_FOOT_X, RIGHT_FOOT_Y, RIGHT_FOOT_Z]
MIN_POS = [-20, SHIFT_WEIGTH_MIN, SHIFT_HEIGTH_MIN, -20, SHIFT_WEIGTH_MIN, SHIFT_HEIGTH_MIN]
MAX_POS = [20, SHIFT_WEIGTH_MAX, SHIFT_HEIGTH_MAX, 20, SHIFT_WEIGTH_MAX, SHIFT_HEIGTH_MAX]

ALL_BODY_NAMES = ["lhr", "lha", "lhe", "lkk", "laa", "lae", "lsr", "lsa", "lee", "rhr", "rha", "rhe", "rkk", "raa", "rae", "rsr", "rsa", "ree"]
ALL_BODY_FULL_NAMES = ["Head Yaw: ", "Head Roll: ",
                        "Left Shoulder Rotator: ", "Left Shoulder Aductor: ", "Left Elbow: ",
                        "Right Shoulder Rotator: ", "Right Shoulder Aductor: ", "Right Elbow: ",
                        "Left Hip Rotator: ", "Left Hip Aductor: ", "Left Hip Extendor: ",
                        "Left Knee: ", "Left Ankle Aductor: ", "Left Ankle Extendor: ",
                        "Right Hip Rotator: ", "Right Hip Aductor: ", "Right Hip Extendor: ",
                        "Right Knee: ", "Right Ankle Aductor: ", "Right Ankle Extendor: "]

FORWARD = 1
BACKWARD = -1

SPEED = 95

# Pygame Variables
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)

SCREEN_WIDTH = 800
SCREEN_HEIGHT = 700