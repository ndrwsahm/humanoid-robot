# Humanoid Robot Controller

This repository contains a Windows desktop GUI and Raspberry Pi firmware for a
20-servo humanoid robot built around PCA9685 servo controllers. The GUI connects
to the robot over SSH, installs and checks firmware, and provides manual,
controller, calibration, and motion-planning screens.

This is a hardware-specific project, not a plug-and-play controller for every
robot. You must adapt the robot ID, servo mapping, pin assignments, pulse-width
limits, geometry, network addresses, and startup angles to your own hardware
before enabling real servos.

## Safety first

- Test the GUI in simulation before connecting a powered robot.
- For the first real tests, support the robot so it cannot fall, keep people
  clear of moving joints, and be ready to remove servo power.
- Verify each servo's direction, joint mapping, mechanical travel, and safe
  pulse-width range before running a gait or profile.
- Do not assume the default angles, geometry, pin numbers, or PWM limits are
  safe for your build.
- The software does not provide a hardware emergency stop. Use an independent
  way to remove servo power.

## 1. Download the repository

Install Git for Windows and a supported 64-bit Python version (Python 3.10 or
3.11 is recommended). In PowerShell, run:

```powershell
git clone https://github.com/ndrwsahm/humanoid-robot.git
cd humanoid-robot\code
```

You can also use GitHub's **Code > Download ZIP**, extract the repository, and
open PowerShell in its `code` directory.

## 2. Install the desktop GUI dependencies

Create and activate a virtual environment from the `code` directory:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install numpy==1.26.4 "opencv-python<4.12" "Pillow<10" pygame paramiko torch
```

Tkinter is included with the standard Windows Python installer. If it is
missing, rerun the Python installer and enable the Tcl/Tk option. PyTorch is
imported when the application starts, including when you do not use the AI
feature.

There is currently no dependency lockfile or `requirements.txt`; the command
above lists the desktop packages imported by the application. A compatible
PyTorch wheel may take time to download.

## 3. Prepare the Raspberry Pi servo controller

1. Install Raspberry Pi OS and connect the Pi and Windows computer to the same
   network.
2. Create or choose a dedicated Pi user for the robot. The firmware currently
   derives the robot configuration ID from the digits in the Pi username (for
   example, `robot42` uses ID `42`). If your username has no digits, adapt
   `_firmware/utility_functions/username_id.py` before running the firmware.
3. Enable SSH and I2C on the Pi. Connect the PCA9685 boards and servo power
   according to your hardware design. This project initializes PCA9685 boards
   at I2C addresses `0x41` and `0x40`; confirm these addresses and all wiring
   for your build.
4. Configure the Pi's robot settings in
   `code/_firmware/configs/<robot-id>/settings.ini`. At a minimum, review the
   leg lengths, servo channel assignments, default and soft-start angles,
   angle limits, PWM ranges, IMU offsets, and walking settings. Treat the
   checked-in settings as examples, not known-safe values for your robot.

The optional **Run Raspi Config** action runs
`code/_firmware/pi_config.sh` on the selected Pi. Review that script first: it
enables system services and installs packages using `sudo`, `apt`, and pip.
Only run it on a Pi you administer, and satisfy any prompts shown in the GUI's
status output. It is not required if the Pi is already provisioned with the
needed packages and services.

The firmware uses PCA9685 servo control and imports an MPU6050 driver. The Pi
setup script installs the corresponding packages. Camera/AI dependencies are
needed only for those features; the second camera Pi is optional.

## 4. Set up this robot's desktop configuration

The application selects its configuration using `ID` in
`code/globals.py`. Set this to your robot's numeric ID, then create a matching
folder and configuration file:

```text
code/configurations/<robot-id>/configuration.ini
```

Use an existing configuration file as a template, then update the `[HUMANOID_VARS]`
values for your setup:

- `HOSTNAME` and `USERNAME`: servo-control Pi network address and user.
- `PASSWORD`: password for that Pi user. The current app reads this from the
  INI file, so keep the file private and never commit or share real credentials.
- `FIRMWARE_LOCAL_LOCATION`: absolute path to this checkout's `code/_firmware`.
- `FIRMWARE_REMOTE_LOCATION`: absolute remote `_firmware` directory, such as
  `/home/<pi-user>/Documents/_firmware`.
- `INSTRUMENTS_REMOTE_LOCATION`: instruments directory under that firmware
  folder.

Use unique credentials for your robot; do not reuse any credentials found in
sample configuration files. Before publishing a fork or pushing changes, make
sure no password or private network address has been added to tracked files.

The current app expects one numeric `ID` for the desktop-side configuration and
the Pi-side settings folder. Keep these aligned, or adapt the configuration
lookup code for your setup.

## 5. Start the GUI and connect

From the `code` directory, with the virtual environment active:

```powershell
python main.py
```

1. Start with **Simulate** enabled and try the GUI before connecting to hardware.
2. Select the servo Pi in the **Pi 3 / Pi Zero** selector, then click **Servo
   SSH**.
3. Confirm the connection indicator shows **Servo: Yes**. The Firmware CRC32
   box compares local and remote firmware; **Match** means the firmware files
   agree, while **Install needed** means they differ.
4. If they differ, click **Install Firmware**. This synchronizes the configured
   remote `_firmware` folder, replacing stale files there. Check the CRC again
   afterward.
5. To operate the real robot, turn **Simulate** off, keep the robot supported,
   then open **Manual Control**. If the servo Pi is not connected, the app
   falls back to simulation for manual and controller modes.

For SSH failures, check that the Pi address is reachable, SSH is enabled, the
username/password are correct, and the configured remote path is writable.

## 6. Determine servo PWM ranges (servos not installed)

Set PWM ranges before installing the servos in the robot. Connect each servo
electrically to its assigned PCA9685 output, but keep it mechanically free:
do not install the servo in the robot or attach linkages that could hit the
robot or another object. This lets you measure its output angle without
forcing the mechanism against a stop.

1. Semi-configure the Raspberry Pi first: enable I2C, install the firmware
   dependencies, and configure the PCA9685 addresses and leg servo channel
   mapping. The Pi must be able to run the servo firmware.
2. With servo power off, connect one loose servo at a time to its assigned
   PCA9685 output and provide a suitable servo power supply. Keep hands and
   loose wires clear of the output shaft. Never connect a servo directly to Pi
   GPIO.
3. Connect **Servo SSH**, turn **Simulate** off, and open **PWM Servos**. The
   GUI sends commands to the remote PWM calibration firmware. Supervise each
   servo throughout the test.
4. Start with conservative minimum and maximum pulse widths based on the
   servo manufacturer's specifications. For each servo, adjust its PWM
   minimum and maximum while testing slider commands at 0°, 90°, and 180°.
   Aim for the physical output to measure 0° at a 0° command, 90° at 90°, and
   180° at 180°.
5. A servo horn or a piece of tape attached to the output shaft can serve as a
   pointer. Use a protractor or clear angle reference behind it to measure the
   output. Make small PWM changes and retest. Stop immediately if a servo
   buzzes, stalls, heats up, or reaches its internal travel limit; do not force
   it beyond its specified mechanical range.
6. Enter the final pulse-width limits in the servo's row and select its
   checkbox to save them. Repeat for each leg servo. Unchecked joints retain
   their existing saved ranges.
7. Click **Calibrate Servos** to save selected ranges to
   `code/_firmware/configs/<robot-id>/settings.ini`. Return to startup, click
   **Install Firmware**, and confirm the firmware CRCs match.
8. Turn servo power off before proceeding to build the robot.

The PWM calibration screen and firmware currently handle the 12 leg servos;
do not assume their limits apply to arm or head servos.

## 7. Build the robot

After determining the loose servos' PWM ranges, assemble the robot using the
mechanical design and wiring plan for your build.

1. Turn off and disconnect servo power before installing servo horns or
   assembling joints.
2. Align each horn and linkage to the intended neutral reference: hips
   straight, knees bent to 90°, and ankles straight. The neutral slider angle
   for each joint is 90°.
3. Install the servos, horns, and linkages, then connect each servo to its
   configured PCA9685 channel. Make sure wiring cannot catch in moving joints.
4. With the robot supported and servo power off, check that joints can move
   freely through their expected mechanical range. Look for binding,
   collisions, or incorrectly oriented linkages.
5. Recheck the channel map, servo direction, PWM ranges, and mechanical limits
   in `code/_firmware/configs/<robot-id>/settings.ini` before applying power.

Do not power the assembled robot until you have verified that the joints move
freely and that the robot is supported against falling.

## 8. Calibrate leg angle offsets

The neutral reference for this robot is 90° at each leg joint: hips straight,
knees bent to 90°, and ankles straight. This is the intended mechanical pose
at the neutral slider setting; it does not mean every leg segment points in the
same direction.

1. Connect **Servo SSH**, install the robot-specific settings, build the robot,
   and support it so it cannot fall.
2. Open **Calibrate Servos**. The sliders command the robot as you move them.
3. Set/check each leg joint against the 90° neutral reference. Move cautiously
   and verify the corresponding physical joint after each adjustment. If a
   joint does not reach the neutral pose at 90°, stop and verify its channel
   mapping, servo direction, horn alignment, PWM limits, and mechanics before
   saving.
4. Click **Calibrate Servos** to write the selected 12 leg defaults to
   `code/_firmware/configs/<robot-id>/settings.ini`.
5. Return to startup, click **Install Firmware** to upload the updated
   settings, and confirm the firmware CRCs match.

Do not use the calibration screen with an unsupported robot or with people
near moving joints. This save action persists leg defaults, not arm or head
calibration.

## 9. Create and play a custom motion profile

1. Open **Plan Movement**. Connect the servo Pi first for real-robot playback;
   without SSH, use simulation.
2. Choose **Angles** or **Kinematics** mode and set a pose with the sliders.
3. Set **Move (s)** for transition time and **Hold (s)** for how long the pose
   remains in place. Click **Save Position** to add the pose and its timing.
4. Repeat for each pose in the sequence. Profiles currently store the 12 leg
   angles; the arm and head stay at their current values during playback.
5. Enter a filename in the file-name box and click **Save to File**. Use a
   filename such as `my_walk.ini`; profiles are stored under
   `code/utilities/custom_profiles`.
6. Select the saved profile from the profile list (double-click its filename),
   adjust **Overall move speed** if desired, then click **Run Custom Profile**.
   The speed multiplier scales transition time; holds remain at their saved
   duration. Use **Stop Playback** to stop.

Start with a short, low-risk profile and verify every pose in simulation before
running it on the supported robot.

## 10. Optional: connect a second camera Pi

The camera Pi is not required for servo control, calibration, or motion
profiles.

1. In the desktop configuration, set `HOSTNAME_CAMERA`,
   `USERNAME_CAMERA`, `PASSWORD_CAMERA`,
   `FIRMWARE_REMOTE_LOCATION_CAMERA`, and
   `INSTRUMENTS_REMOTE_LOCATION_CAMERA`.
2. Click **Camera SSH** or **Both SSH**. The camera connection indicator and
   camera firmware CRC are shown separately.
3. Install firmware to the camera Pi only if that Pi needs the project's
   camera firmware. **Test Camera** uses the camera Pi's instruments path.

Use **Servo SSH** for robot motion. Camera commands do not replace the servo
control connection.

## 11. Optional: Xbox controller mode

With a compatible controller connected to the Windows computer, open
**Controller Mode**. Current default mappings are:

- D-pad: up walks forward, down walks backward, left/right turn.
- Right stick: shifts weight forward/back and left/right.
- Left trigger: shifts height down; right trigger: shifts height up.

Controller axis numbering can vary by device. Confirm the mapping in simulation
before moving the robot.

## Troubleshooting

- **GUI fails during startup:** run it from `code` with the virtual environment
  activated; confirm the listed Python packages installed successfully.
- **Pi does not connect:** verify both computers are on the same network,
  confirm the Pi address and user in `configuration.ini`, and enable SSH.
- **CRC mismatch after installation:** confirm the selected Pi and remote path
  are correct, install to the Pi again, and check the CRC afterward. The CRC
  covers files under `_firmware`, not the rest of the repository.
- **PCA9685 initialization fails:** verify I2C is enabled, power and ground are
  correct, SDA/SCL are connected, and the board address matches `0x41`/`0x40`.
- **Robot does not move:** verify real mode is selected, Servo SSH is connected,
  the remote firmware is running, the servo power supply is on, and each
  channel/pin mapping matches the hardware.
- **Unexpected or unsafe motion:** stop the application and remove servo power;
  recheck servo direction, settings, pulse-width ranges, mechanical limits,
  and the current pose before trying again.

## Project layout

- `code/main.py` — desktop application and screen/event handling.
- `code/GUIs/` — Tkinter GUI screens.
- `code/configurations/<id>/` — desktop connection and path settings.
- `code/_firmware/` — Raspberry Pi firmware, robot settings, and Pi setup script.
- `code/utilities/custom_profiles/` — saved motion profiles.
- `code/assets/` and `code/GUIs/assets/` — GUI images.

## Release notes

### Unreleased

#### Added

- Timed motion-profile keyframes with per-pose move and hold durations, an
  overall move-speed control, and stoppable, non-blocking playback.
- Backward-compatible timing defaults for motion profiles without per-keyframe
  timing values.
- Firmware CRC32 comparison in the startup GUI to show whether local and
  remote firmware trees match.
- Servo-Pi, camera-Pi, and combined SSH connection options, with clearer
  remote diagnostic output.

#### Changed

- Controller mappings: D-pad directions control walking and turns, the right
  stick shifts weight, and the triggers adjust robot height.
- Manual-control pose synchronization so standing and weight shifts keep the
  GUI sliders aligned with the commanded robot pose.
- Firmware installation now synchronizes the remote firmware tree, removes
  stale files, and excludes Python cache files that could cause CRC mismatches.
- Startup controls and diagnostics were reorganized for clearer actions and
  status display.
- Custom-profile playback updates the visible pose controls and preserves the
  current arm and head positions while playing leg keyframes.

#### Fixed

- Leg forward-kinematics angle indexing to match inverse kinematics and the
  six-angle leg representation.
- Gait pose ordering, standing transitions, and turn-direction handling, with
  validation before joint commands are sent.
- Handling of malformed firmware commands and gait input, including clearer
  PCA9685 initialization errors.
- PWM calibration command parsing and delivery of calibration commands from
  the GUI.
- Calibration-screen exit handling and custom-profile timing/playback handling.

#### Hardware-testing note

Verify servo mappings, PWM limits, joint geometry, Pi addresses, and
calibration angles for your robot; example settings are not guaranteed safe.
Physical testing with the Raspberry Pi, controller, and robot is still
required. Begin in simulation, support the robot during tests, and have an
independent way to remove servo power.
