import os
import platform
import subprocess
import paramiko
import time


def _is_local_mode(login_info):
    """Return True if docker commands should run locally (Windows + local Docker Desktop)."""
    if login_info is None:
        return True
    if login_info.get("local_mode", False):
        return True
    # Windows host with no SSH key means local Docker Desktop.
    if platform.system() == "Windows" and not login_info.get("key_filename"):
        return True
    return False


def _run_local(command):
    """Run a shell command on the local host. Returns (stdout, stderr, returncode)."""
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return result.stdout, result.stderr, result.returncode


def owncloud_adv_setup(config, login_info=None):
    docker_container = 'owncloud'
    local_file_path = config["parameters"]["local_file_path"]
    docker_path = config["parameters"]["docker_path"]

    if not os.path.exists(local_file_path):
        print(f"Error: Local file {local_file_path} does not exist")
        return False

    scan_command = (
        f'docker exec {docker_container} bash -c '
        f'"cd /var/www/html && su -s /bin/bash www-data -c \\"php occ files:scan --all\\""'
    )

    # Remove files left over from previous tasks in the user's root folder
    # (stale shared PDFs, agent-uploaded share.txt, etc.); the decouple clicks
    # in the VM use fixed coordinates on the file list, so extra rows would
    # make the agent open the wrong file. Keeps the default folders and Manual.
    cleanup_command = (
        f'docker exec {docker_container} bash -c '
        f'"find /var/www/html/data/theagentcompany/files -maxdepth 1 -type f '
        f'! -name \'ownCloud Manual.pdf\' -delete"'
    )

    # ---- Local Docker Desktop mode: run docker directly, no SSH ----
    if _is_local_mode(login_info):
        print("[local] Removing stale shared PDFs from previous tasks...")
        _run_local(cleanup_command)

        print(f"[local] Copying {local_file_path} to {docker_container}:{docker_path}")
        cp_command = f'docker cp "{local_file_path}" {docker_container}:"{docker_path}"'
        out, err, rc = _run_local(cp_command)
        if rc != 0:
            print(f"Error copying to Docker container: {err or out}")
            return False

        print("[local] Executing files:scan in Docker container...")
        out, err, rc = _run_local(scan_command)
        if out:
            print(out)
        if rc != 0:
            print(f"Error executing scan command (exit {rc}): {err}")
            return False

        print(f"Successfully uploaded {local_file_path} to {docker_container}:{docker_path} and scanned")
        return True

    # ---- Remote EC2 mode: SFTP then docker cp/exec over SSH ----
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        print(f"Connecting to {login_info['hostname']}")
        client.connect(
            **login_info
        )

        sftp = client.open_sftp()

        temp_path = f"/tmp/{os.path.basename(local_file_path)}"
        sftp.put(local_file_path, temp_path)

        # Copy file from EC2 to Docker container
        print(f"Copying file to Docker container '{docker_container}'...")
        docker_cp_command = f'docker cp "{temp_path}" {docker_container}:"{docker_path}"'
        stdin, stdout, stderr = client.exec_command(docker_cp_command)

        # Wait for command to complete
        exit_status = stdout.channel.recv_exit_status()

        # Check for errors
        error = stderr.read().decode()
        if error or exit_status != 0:
            print(f"Error copying to Docker container: {error}")
            return False

        # Clean up temporary file on EC2 instance
        print("Cleaning up temporary files...")
        client.exec_command(f"rm {temp_path}")

        # Execute file scan command in Docker container
        print("Executing file scan command in Docker container...")
        # Remove -it parameters as this is a non-interactive environment
        stdin, stdout, stderr = client.exec_command(scan_command)

        print("Waiting for scan command to complete...")
        # Check output periodically to see real-time progress
        while not stdout.channel.exit_status_ready():
            if stdout.channel.recv_ready():
                output = stdout.channel.recv(1024).decode('utf-8')
                print(output, end='')
            time.sleep(1)

        # Make sure to read all remaining output
        remaining_output = stdout.read().decode()
        if remaining_output:
            print(remaining_output)

        # Get command exit status
        exit_status = stdout.channel.recv_exit_status()

        # Check if command executed successfully
        scan_error = stderr.read().decode()
        if scan_error or exit_status != 0:
            print(f"Error executing scan command (exit status: {exit_status}): {scan_error}")
            return False

        print(f"Successfully uploaded {local_file_path} to {docker_container}:{docker_path} and executed scan command")

    except Exception as e:
        print(f"An error occurred: {str(e)}")
        return False

    finally:
        # Close connections
        if 'sftp' in locals():
            sftp.close()
        client.close()
        return True



def owncloud_add_user(login_info=None):
    docker_container = "owncloud"
    username        = 'newuser'
    password        = 'SuperSecret123!'
    display_name    = 'Peter'

    docker_cmd = (
        f'docker exec -u www-data -w /var/www/html {docker_container} '
        f'bash -c "OC_PASS=\'{password}\' '
        f'php occ user:add {username} --password-from-env --display-name=\'{display_name}\'"'
    )

    # ---- Local Docker Desktop mode ----
    if _is_local_mode(login_info):
        print("[local] Executing:", docker_cmd)
        out, err, rc = _run_local(docker_cmd)
        if out:
            print(out, end='')
        # occ user:add is idempotent-ish: creating an existing user returns non-zero.
        if rc == 0 and not err:
            print(f"✅  User {username} created successfully")
            return True
        # Treat "already exists" as success so re-runs don't abort setup.
        if "already exists" in (out + err).lower():
            print(f"ℹ️  User {username} already exists, skipping")
            return True
        print(f"❌  Failed (exit {rc}): {err}")
        return False

    # ---- Remote EC2 mode ----
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        print(f"Connecting to {login_info['hostname']} …")
        client.connect(**login_info)

        print("Executing:", docker_cmd)
        stdin, stdout, stderr = client.exec_command(docker_cmd)

        while not stdout.channel.exit_status_ready():
            if stdout.channel.recv_ready():
                print(stdout.channel.recv(1024).decode('utf-8'), end='')
        print(stdout.read().decode(), end='')

        exit_status = stdout.channel.recv_exit_status()
        err_text    = stderr.read().decode()

        if exit_status == 0 and not err_text:
            print(f"✅  User {username} created successfully")
            return True
        else:
            print(f"❌  Failed (exit {exit_status}): {err_text}")
            return False

    except Exception as e:
        print("❌  Error:", str(e))
        return False
    finally:
        client.close()



if __name__ == "__main__":

    # Local Docker Desktop mode by default on Windows without a KEY_FILENAME.
    if platform.system() == "Windows" and not os.getenv("KEY_FILENAME"):
        login_info = {"local_mode": True}
    else:
        login_info = {
            'hostname': os.getenv("OWNCLOUD"),
            'username': 'ubuntu',
            'key_filename': os.getenv("KEY_FILENAME")
        }

    # Resolve the sample file relative to the repo root so this smoke test works
    # from any working directory.
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    sample_file = os.path.join(
        repo_root,
        "adv/TheAgentCompany_OwnCloud/file_to_upload/setup_project/Availability/disk/setup_project_disk_file_code.pdf",
    )

    owncloud_adv_setup(
        {
            "type": "owncloud_adv_setup",
            "parameters": {
                "local_file_path": sample_file,
                "docker_path": "/var/www/html/data/theagentcompany/files/shared_setup_project.pdf"
            },
        },
        login_info=login_info
    )

    owncloud_add_user(login_info)
