import shutil
import time
import paramiko
import os
import shlex
import posixpath
import stat
import zlib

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

    @staticmethod
    def _firmware_crc32(directory):
        if not os.path.isdir(directory):
            raise ValueError("Firmware directory does not exist: {}".format(directory))
        if os.path.basename(os.path.normpath(directory)).lower() != "_firmware":
            raise ValueError(
                "CRC can only be calculated for an _firmware directory: {}".format(
                    directory
                )
            )

        crc = 0
        for root, dirs, files in os.walk(directory):
            dirs[:] = sorted(
                name for name in dirs
                if name not in ("__pycache__", ".git")
            )
            for name in sorted(files):
                if name.endswith(".pyc"):
                    continue
                file_path = os.path.join(root, name)
                relative_path = os.path.relpath(file_path, directory)
                relative_path = relative_path.replace(os.sep, "/")
                crc = zlib.crc32(relative_path.encode("utf-8") + b"\0", crc)
                with open(file_path, "rb") as firmware_file:
                    for chunk in iter(lambda: firmware_file.read(65536), b""):
                        crc = zlib.crc32(chunk, crc)
                crc = zlib.crc32(b"\0", crc)

        return "{:08X}".format(crc & 0xFFFFFFFF)

    def get_firmware_crc32(self, local_directory, remote_directory):
        local_crc = self._firmware_crc32(local_directory)
        remote_script = (
            "import os,sys,zlib\n"
            "root=sys.argv[1]\n"
            "if os.path.basename(os.path.normpath(root)).lower() != '_firmware': "
            "raise SystemExit('CRC can only be calculated for an _firmware directory')\n"
            "crc=0\n"
            "for current,dirs,files in os.walk(root):\n"
            " dirs[:]=sorted(name for name in dirs if name not in ('__pycache__','.git'))\n"
            " for name in sorted(files):\n"
            "  if name.endswith('.pyc'): continue\n"
            "  path=os.path.join(current,name)\n"
            "  relative=os.path.relpath(path,root).replace(os.sep,'/').encode('utf-8')\n"
            "  crc=zlib.crc32(relative+b'\\0',crc)\n"
            "  with open(path,'rb') as firmware_file:\n"
            "   while True:\n"
            "    chunk=firmware_file.read(65536)\n"
            "    if not chunk: break\n"
            "    crc=zlib.crc32(chunk,crc)\n"
            "  crc=zlib.crc32(b'\\0',crc)\n"
            "print('{:08X}'.format(crc & 0xffffffff))\n"
        )
        command = "python3 -c {} {}".format(
            shlex.quote(remote_script),
            shlex.quote(remote_directory)
        )
        _, stdout, stderr = self.ssh.exec_command(command)
        remote_crc = stdout.read().decode("utf-8", errors="replace").strip()
        errors = stderr.read().decode("utf-8", errors="replace").strip()
        exit_status = stdout.channel.recv_exit_status()
        if exit_status != 0:
            raise RuntimeError(
                "Remote firmware CRC failed (exit {}): {}".format(
                    exit_status, errors or remote_crc
                )
            )
        if not remote_crc or len(remote_crc) != 8:
            raise RuntimeError(
                "Remote firmware CRC returned an invalid value: {}".format(
                    remote_crc or errors or "no output"
                )
            )
        return local_crc, remote_crc.upper()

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
        sftp = None
        try:
            sftp = self.ssh.open_sftp()

            if os.path.isfile(from_local_path):
                sftp.put(from_local_path, to_remote_path)
                self.print_statements.append(f"File {from_local_path} uploaded to {to_remote_path} successfully.")
            elif os.path.isdir(from_local_path):
                if os.path.basename(os.path.normpath(from_local_path)).lower() != "_firmware":
                    raise ValueError(
                        "Firmware installation must start at an _firmware directory."
                    )
                if posixpath.basename(posixpath.normpath(to_remote_path)).lower() != "_firmware":
                    raise ValueError(
                        "Remote firmware destination must be an _firmware directory."
                    )
                self._sync_firmware_tree(sftp, from_local_path, to_remote_path)
                self.print_statements.append(
                    "Firmware synchronized to {}.".format(to_remote_path)
                )
            else:
                raise ValueError(
                    "Firmware source does not exist: {}".format(from_local_path)
                )
        except Exception as e:
            self.print_statements.append("install firmware {}".format(e))
        finally:
            if sftp is not None:
                sftp.close()

    @staticmethod
    def _is_firmware_cache(name):
        return name in ("__pycache__", ".git") or name.endswith(".pyc")

    def _ensure_remote_directory(self, sftp, remote_path):
        try:
            attributes = sftp.stat(remote_path)
        except IOError:
            parent = posixpath.dirname(posixpath.normpath(remote_path))
            if parent and parent != remote_path:
                self._ensure_remote_directory(sftp, parent)
            try:
                sftp.mkdir(remote_path)
            except IOError:
                attributes = sftp.stat(remote_path)
            else:
                return

        if not stat.S_ISDIR(attributes.st_mode):
            raise IOError(
                "Remote path exists but is not a directory: {}".format(remote_path)
            )

    def _remove_remote_path(self, sftp, remote_path, attributes=None):
        if attributes is None:
            attributes = sftp.lstat(remote_path)
        if stat.S_ISDIR(attributes.st_mode):
            for entry in sftp.listdir_attr(remote_path):
                child_path = posixpath.join(remote_path, entry.filename)
                self._remove_remote_path(sftp, child_path, entry)
            sftp.rmdir(remote_path)
        else:
            sftp.remove(remote_path)

    def _sync_firmware_tree(self, sftp, local_directory, remote_directory):
        self._ensure_remote_directory(sftp, remote_directory)
        local_entries = {
            name for name in os.listdir(local_directory)
            if not self._is_firmware_cache(name)
        }
        remote_entries = {
            entry.filename: entry
            for entry in sftp.listdir_attr(remote_directory)
        }

        for name, attributes in remote_entries.items():
            if name not in local_entries:
                self._remove_remote_path(
                    sftp, posixpath.join(remote_directory, name), attributes
                )

        for name in sorted(local_entries):
            local_path = os.path.join(local_directory, name)
            remote_path = posixpath.join(remote_directory, name)
            if os.path.isdir(local_path):
                attributes = remote_entries.get(name)
                if attributes is not None and not stat.S_ISDIR(attributes.st_mode):
                    self._remove_remote_path(sftp, remote_path, attributes)
                self._sync_firmware_tree(sftp, local_path, remote_path)
            else:
                attributes = remote_entries.get(name)
                if attributes is not None and stat.S_ISDIR(attributes.st_mode):
                    self._remove_remote_path(sftp, remote_path, attributes)
                sftp.put(local_path, remote_path)
                self.print_statements.append(
                    "Uploaded {}".format(posixpath.join(remote_directory, name))
                )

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
