import shutil
import time
import paramiko
import os
import shlex

class SSH_TX_Comms:
    def __init__(self, hostname, username, password, location):
        self.hostname = hostname
        self.username = username
        self.password = password

        self.file_location_on_pi = location

        self.connection = False
        self.print_statements = []

        self.load()
        self.new()

    def new(self):
        pass

    def load(self):
        pass

    def update(self, command):
        self.send_user_input(command)
        if self.connection:
            self.response = self.receive_response()

    def connect_ssh(self):
        attempts = 0

        self.print_statements.append("\nConnecting SSH...\n")

        self.ssh = paramiko.SSHClient()
        self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        self.print_statements.append(f" Connecting to {self.hostname} and username: {self.username}")
        try:
            self.ssh.connect(hostname=self.hostname, username=self.username, password=self.password)

            time.sleep(0.5)

            stdin, stdout, stderr = self.ssh.exec_command("ls")
            self.print_statements.append(stdout.readlines())

            self.invoke_shell()
            self.connection = True

            return True
 
        except Exception as e:
            self.print_statements.append(f"Unable to Connect! {e}")

            self.connection = False
            
            return False

    def run_manual_control(self, file_path, recal_servos):
        script_path = os.path.join(file_path, "manual_control.py").replace("\\", "/")
        quoted_script_path = shlex.quote(script_path)
        recalibration_arg = "recal" if recal_servos else "no_recal"
        full_file_path = (
            f"if python3 -m py_compile {quoted_script_path} 2>&1; then "
            "echo 'FIRMWARE_STATUS: Syntax check passed; starting manual_control.py'; "
            f"python3 -u {quoted_script_path} ssh {recalibration_arg} 2>&1; "
            "status=$?; "
            "if [ \"$status\" -eq 0 ]; then "
            "echo 'FIRMWARE_STATUS: manual_control.py exited normally'; "
            "else "
            "echo \"FIRMWARE_ERROR: manual_control.py exited with status $status\"; "
            "fi; "
            "else "
            "status=$?; "
            "echo \"FIRMWARE_ERROR: manual_control.py syntax check failed (exit $status)\"; "
            "fi\n"
        )

        try:
            if self.send_user_input(full_file_path):
                self.print_statements.append("Sent syntax check and manual-control launch to the robot.")

        except Exception as e:
            self.print_statements.append(f"run manual control {e}")

    def run_calibrate_servos(self, file_path, recal_servos):
        # Need to run script to wait for user input

        arg1 = 'ssh'

        if recal_servos:
            arg2 = 'recal'
        else:
            arg2 = 'no_recal'
        full_file_path = 'python3 ' + file_path + '/calibrate_servos.py ' + arg1 + " " + arg2 + '\n'

        try:
            #self.invoke_shell()
            #self.print_statements.append("Interactive shell started")
            self.send_user_input(full_file_path)
            self.print_statements.append(f"Running file at the following location: {full_file_path}")

        except Exception as e:
            self.print_statements.append(f"run calibrate control {e}")

    def run_pwm_calibrate_servos(self, file_path, recal_servos):
        # Need to run script to wait for user input

        arg1 = 'ssh'

        if recal_servos:
            arg2 = 'recal'
        else:
            arg2 = 'no_recal'
        full_file_path = 'python3 ' + file_path + '/pwm_calibrate_servos.py ' + arg1 + " " + arg2 + '\n'

        try:
            #self.invoke_shell()
            #self.print_statements.append("Interactive shell started")
            self.send_user_input(full_file_path)
            self.print_statements.append("Running file at the following location: " + full_file_path)

        except Exception as e:
            self.print_statements.append(f"run pwm control {e}")

    def run_test(self, file_path, file_name):
        # Need to run script to wait for user input
        full_file_path = 'python3 -u ' + file_path + '/' + file_name  + '.py\n'
       
        try:
            #self.invoke_shell()
            #self.print_statements.append("Interactive shell started")
            self.send_user_input(full_file_path)
            # TODO need readback
        except Exception as e:
            self.print_statements.append(f"run test control {e}")
    
    def run_camera(self, file_path, file_name):
        # Need to run script to wait for user input
        full_file_path = 'python3 -u ' + file_path + '/' + file_name  + '.py\n'
       
        try:
            self.send_command(full_file_path)
        except Exception as e:
            self.print_statements.append(f"run camera {e}")

    def run_firmware(self, file_path):
        try:
            command = f"python3 -u {file_path}/firmware.py"
            self.send_user_input(command + "\n")
            self.print_statements.append(f"Running firmware at: {command}")
        except Exception as e:
            self.print_statements.append(f"run firmware {e}")

    def run_config(self, file_path):
        self.print_statements.append("Running chmod..")
        self.send_user_input(f"chmod +x {file_path}/pi_config.sh\n")
        self.print_statements.append("Chmod finished")

        self.print_statements.append("Running bash...")
        self.send_user_input(f"bash {file_path}/pi_config.sh\n")
        self.print_statements.append("Bash finished")

    def run_reboot(self, file_path):
        self.print_statements.append("Running chmod..")
        self.send_user_input(f"chmod +x {file_path}/rebot.sh\n")
        self.print_statements.append("Chmod finished")

        self.print_statements.append("Running reboot script...")
        self.send_user_input(f"bash {file_path}/rebot.sh\n")
        self.print_statements.append("Reboot command sent")

    def send_command(self, command):
        stdin, stdout, stderr = self.ssh.exec_command(command)
        output = stdout.read().decode("utf-8", errors="replace").strip()
        errors = stderr.read().decode("utf-8", errors="replace").strip()
        exit_status = stdout.channel.recv_exit_status()

        self.print_statements.append(f"$ {command.strip()}")
        if output:
            self.print_statements.append(output)
        if errors:
            self.print_statements.append(f"STDERR:\n{errors}")
        self.print_statements.append(f"Exit status: {exit_status}")

    def invoke_shell(self):
        try:
            self.channel = self.ssh.invoke_shell()
        except Exception as e:
            self.print_statements.append(f"invoke shell {e}")

    def send_user_input(self, command):
        try:
            self.channel.send(command)
            return True
        except Exception as e:
            self.print_statements.append(f"send user input {e}")
            return False

    def install_firmware(self, from_local_path, to_remote_path):
        try:
            sftp = self.ssh.open_sftp()

            if os.path.isfile(from_local_path):
                sftp.put(from_local_path, to_remote_path)
                self.print_statements.append(f"File {from_local_path} uploaded to {to_remote_path} successfully.")
            elif os.path.isdir(from_local_path):
                try:
                    self.create_folder_if_not_exist(to_remote_path)
                    #sftp.mkdir(to_remote_path)
                    self.print_statements.append(f"Remote Directory Created: {to_remote_path}")
                except IOError as e:
                    if "File exists" not in str(e):
                        self.print_statements.append(f"Error creating remote directory {to_remote_path}: {e}")
                        return
                
                for item in os.listdir(from_local_path):
                    local_item_path = os.path.join(from_local_path, item)
                    remote_item_path = os.path.join(to_remote_path, item).replace("\\", "/")
                    self.install_firmware(local_item_path, remote_item_path)

            sftp.close()
        except Exception as e:
            self.print_statements.append(f"install firmware {e}")

    def uninstall_firmware(self, remote_path):
        try:
            self.print_statements.append(f"Removing firmware directory: {remote_path}")
            self.send_user_input(f"rm -rf {remote_path}\n")
            self.print_statements.append("Firmware removed.")
        except Exception as e:
            self.print_statements.append(f"uninstall firmware {e}")

    def create_folder_if_not_exist(self, remote_path):
        self.send_command("mkdir -p " + remote_path)

    def create_file_if_not_exist(self, remote_path):
        self.send_command("touch " + remote_path + "\n")

    def receive_response(self):
        try:
            output = []
            while self.channel.recv_ready():
                output.append(self.channel.recv(1024))

            if output:
                return b"".join(output).decode("utf-8", errors="replace")
            
        except Exception as e:
            return f"[SSH ERROR] Failed to receive remote output: {e}"

    def close(self):
        self.channel.send('quit\n')
        self.channel.close()
        self.ssh.close()
