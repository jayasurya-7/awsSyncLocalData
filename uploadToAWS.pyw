import csv
import logging
import os
import sys
import subprocess
import psutil
import zstandard as zstd
from pathlib import Path
 
 
# === Configuration ===
BUCKET_NAME = 'homerclouds'
# BUCKET_NAME = 'homer-data'
 
UPLOAD_STATUS_FILE = "C:/DeviceSetups/Pluto/uploadStatus.txt"
APP_INFO_FILE = "C:/AppSetups/Pluto/appInfo.txt"
LOG_FILE_PATH = "C:/pythonscripts/awsUploaderLog.txt"
LOCK_FILE_PATH = "C:/pythonscripts/upload.lock"
UPLOAD_NEEDED = "upload_needed"
UPLOAD_DONE = "no_upload"
 
 
# === Lock Mechanism ===
def is_another_instance_running():
    if os.path.exists(LOCK_FILE_PATH):
        with open(LOCK_FILE_PATH, 'r') as f:
            try:
                pid = int(f.read().strip())
                if psutil.pid_exists(pid):
                    return True
            except Exception:
                pass
        os.remove(LOCK_FILE_PATH)
    return False
 
def create_lock_file():
    with open(LOCK_FILE_PATH, 'w') as f:
        f.write(str(os.getpid()))
 
def remove_lock_file():
    if os.path.exists(LOCK_FILE_PATH):
        os.remove(LOCK_FILE_PATH)
 
 
# === Logging Setup ===
def initialize_logging():
    logging.basicConfig(
        filename=LOG_FILE_PATH,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
 
# === Upload Status Handling ===
def read_upload_status(filepath):
    if os.path.exists(filepath):
        with open(filepath, mode="r") as file:
            parts = file.read().split(",")
            if len(parts) >= 3:
                return parts[0], parts[1], parts[2],parts[3],parts[4]  # game_path, status, device_name,userid,device_location
    logging.error("Upload status file not found or invalid.")
    return None, None, None
def read_app_info(filepath):
    if os.path.exists(filepath):
        with open(filepath, mode="r") as file:
            parts = file.read().split(",")
            if len(parts) >= 2:
                return parts[0], parts[1], parts[2],parts[3]  # game_path, id,device_location,devicename
    logging.error("Upload status file not found or invalid.")
    return None, None, None
def update_upload_status(filepath, game_path, status, device_name, user_name,device_location):
    try:
        with open(filepath, mode="w") as file:
            file.write(f"{game_path},{status},{device_name},{user_name},{device_location}")
    except Exception as e:
        logging.error(f"Failed to update upload status: {e}")


# === Compression Functions ===
def compress_file(file_path, compression_level=3):
    """Compress a single file using zstandard, returns path to compressed file."""
    try:
        compressed_path = f"{file_path}.zst"
        cctx = zstd.ZstdCompressor(level=compression_level, write_checksum=True)

        with open(file_path, 'rb') as f_in:
            with open(compressed_path, 'wb') as f_out:
                f_out.write(cctx.compress(f_in.read()))

        original_size = os.path.getsize(file_path)
        compressed_size = os.path.getsize(compressed_path)
        ratio = (1 - compressed_size / original_size) * 100

        logging.info(f"Compressed: {file_path} -> {compressed_size} bytes (saved {ratio:.1f}%)")
        return compressed_path
    except Exception as e:
        logging.error(f"Failed to compress {file_path}: {e}")
        return None

def compress_folder(folder_path, compression_level=3):
    """Compress all files in folder (skip .zst, .meta files and already-compressed originals)."""
    compressed_files = []
    try:
        for root, _, files in os.walk(folder_path):
            for file in files:
                file_path = os.path.join(root, file)

                # Skip already compressed files and metadata
                if file.endswith('.zst') or file.endswith('.meta'):
                    logging.info(f"Skipping: {file}")
                    continue

                # Check if compressed version already exists
                compressed_path = f"{file_path}.zst"
                if os.path.exists(compressed_path):
                    # Only recompress if original is newer than compressed
                    original_mtime = os.path.getmtime(file_path)
                    compressed_mtime = os.path.getmtime(compressed_path)

                    if original_mtime <= compressed_mtime:
                        logging.info(f"Skipping (already compressed): {file}")
                        continue

                logging.info(f"Compressing: {file}")
                print(f"Compressing: {file}", flush=True)
                compressed = compress_file(file_path, compression_level)
                if compressed:
                    compressed_files.append((file_path, compressed))

        logging.info(f"Compression complete. Total files compressed: {len(compressed_files)}")
        return compressed_files
    except Exception as e:
        logging.error(f"Error during folder compression: {e}")
        return []

 
 
# === AWS Upload Functions ===
# def run_command(command):
    # logging.info(f"Executing command: {command}")
    # result = subprocess.run(command, shell=True, capture_output=True, text=True)
    #
    # if result.stdout:
        # print("success...!")
        # logging.info("Output:\n" + result.stdout)
    # if result.stderr:
        # stderr = result.stderr.lower()
        #
        # logging.warning("Errors:\n" + result.stderr)
        # for unity purpose
        # if "could not connect to the endpoint url" in stderr:
            # print("ENDPOINT_ERROR - check Internet connection")  # Could not connect to S3
        # if "404" in stderr or "not found" in stderr:
            #
            # print("NOTFOUND Check ID or Place,[Waiting.. to upate form clinician]")
        # elif "ssl" in stderr or "certificate" in stderr:
            # print("SSL_ERROR - check Internet connection")  # Unity can handle this as a network issue  
        # else:
            # print("ERROR")  # Other generic errors
            # upload_config_file()
    # else:
        # logging.info("Command completed successfully.")
#
def run_command(command, total_files=0):
    logging.info(f"Executing command: {command}")
    process = subprocess.Popen(
        command,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    processed_files = 0

    for line in process.stdout:
        line = line.strip()

        # Log all raw output (optional)
        logging.info(line)

        # Detect progress from aws s3 sync (example output contains "upload:" or "download:")
        if "upload:" in line or "download:" in line:
            processed_files += 1
            # Print progress percentage for Unity to read
            if total_files > 0:
                progress = (processed_files / total_files) * 100
                print(f"{progress:.2f}", flush=True)
            else:
                print(f"{processed_files}", flush=True)

        # Optionally detect total files (aws sync sometimes reports it)
        # elif "completed" in line.lower() or "done" in line.lower():
        #     print("100.0", flush=True)

        elif "could not connect to the endpoint url" in line.lower():
            print("ENDPOINT_ERROR - check Internet connection", flush=True)
        elif "404" in line.lower() or "not found" in line.lower():
            print("NOTFOUND Check ID or Place,[Waiting.. to update from clinician]", flush=True)
        elif "ssl" in line.lower() or "certificate" in line.lower():
            print("SSL_ERROR - check Internet connection", flush=True)
        elif "error" in line.lower():
            print("ERROR", flush=True)

    process.wait()

    if process.returncode == 0:
        print("DONE", flush=True)
        logging.info("Command completed successfully.")
        return True
    else:
        logging.error(f"Command failed with return code {process.returncode}")
        print("ERROR", flush=True)
        return False
 
def upload_config_file():
    command = f'aws s3 cp "{LOCAL_CONFIG_PATH}" s3://{BUCKET_NAME}/{PLACE}/patients/{USER_NAME}/{DEVICE_NAME}/configdata.csv'
    run_command(command)
 
def download_config_file():
    command = f'aws s3 cp s3://{BUCKET_NAME}/{PLACE}/patients/{USER_NAME}/{DEVICE_NAME}/configdata.csv "{LOCAL_CONFIG_PATH}"'
    run_command(command)
 
def sync_other_folders(data_folder):
    """Sync uncompressed folders: configdata.csv, sessions/, rom/, applog/"""
    print("COMMAND:uploading config and other files...", flush=True)
    logging.info("Syncing uncompressed files and folders...")

    # Sync entire data folder but EXCLUDE rawdata (we'll sync that separately compressed)
    command = f'aws s3 sync "{data_folder}" s3://{BUCKET_NAME}/{PLACE}/patients/{USER_NAME}/{DEVICE_NAME}/ --exact-timestamps --exclude "rawdata/*" --exclude "*.meta"'
    result = run_command(command, 0)

    if result:
        logging.info("Config and other files sync completed.")
    else:
        logging.error("Config and other files sync failed.")

    return result

def sync_rawdata_folder_compressed(data_folder):
    """Compress and sync rawdata folder."""
    rawdata_folder = os.path.join(data_folder, "rawdata")

    if not os.path.exists(rawdata_folder):
        logging.info("Rawdata folder not found, skipping rawdata sync.")
        return True

    print("COMMAND:compressing rawdata...", flush=True)
    logging.info("Starting rawdata compression...")

    compressed_files = compress_folder(rawdata_folder, compression_level=3)

    if not compressed_files:
        logging.warning("No rawdata files to compress or compression failed.")
        return True

    global total_files
    total_files = len(compressed_files)

    print("COMMAND:uploading rawdata (compressed)...", flush=True)
    print(f"TOTAL_FILES:{total_files}", flush=True)

    # Sync only compressed files from rawdata (exclude .csv and .meta files)
    command = f'aws s3 sync "{rawdata_folder}" s3://{BUCKET_NAME}/{PLACE}/patients/{USER_NAME}/{DEVICE_NAME}/rawdata/ --exact-timestamps --exclude "*.csv" --exclude "*.meta"'
    result = run_command(command, total_files)

    if result:
        logging.info(f"Rawdata sync completed. Compressed files kept for future syncs.")
    else:
        logging.error("Rawdata sync failed.")

    return result

def sync_folder_to_s3(data_folder):
    """Sync data folder: other files (uncompressed) then rawdata (compressed)."""
    print("COMMAND:starting multi-stage upload...", flush=True)
    logging.info("Starting multi-stage upload: config/sessions/rom/applog + rawdata")

    # Step 1: Sync config, sessions, rom, applog (uncompressed)
    other_success = sync_other_folders(data_folder)

    if not other_success:
        print("ERROR - Config sync failed", flush=True)
        logging.error("Config/sessions/rom/applog sync failed, aborting rawdata sync.")
        return False

    # Step 2: Sync rawdata (compressed)
    rawdata_success = sync_rawdata_folder_compressed(data_folder)

    if not rawdata_success:
        print("ERROR - Rawdata sync failed", flush=True)
        logging.error("Rawdata sync failed.")
        return False

    print("COMMAND:all uploads complete", flush=True)
    logging.info("All uploads completed successfully.")
    return True
 
def count_files_to_sync(local_folder):
    print("COMMAND:Counting....",flush=True)
    command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/patients/{USER_NAME}/{DEVICE_NAME}/ --dryrun --exclude "configdata.csv" --exclude "*.meta"'
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
   
    count = sum(1 for line in result.stdout.splitlines() if "upload:" in line or "copy:" in line)
   
    # Optional: debug print if needed
    # print(result.stdout)
   
    return count


# === Main Execution ===
def main():
    if is_another_instance_running():
        print("Another instance is already running. Exiting.")
        logging.info("Another instance is already running. Exiting.")
        sys.exit(0)
 
    create_lock_file()
    initialize_logging()
    print(f"COMMAND:Starting Process...", flush=True)
    try:
        global USER_NAME, DEVICE_NAME, LOCAL_CONFIG_PATH,PLACE,status
        if os.path.exists(APP_INFO_FILE):
            game_path,id,place,device_name= read_app_info(APP_INFO_FILE)
            DEVICE_NAME = device_name
            PLACE = place
            USER_NAME = id
            logging.info("user: %s",)
            data_folder = os.path.join(game_path,USER_NAME,"data")
            local_config_path = os.path.join(data_folder, "configdata.csv")
            LOCAL_CONFIG_PATH = local_config_path
        if os.path.exists(UPLOAD_STATUS_FILE) and not os.path.exists(APP_INFO_FILE):
            game_path,status,device_name,USER_NAME,place= read_upload_status(UPLOAD_STATUS_FILE)
            if not game_path or not status:
                sys.exit(1)
           
            DEVICE_NAME = device_name
            PLACE = place
            logging.info("Script started for user: %s, device: %s", USER_NAME, DEVICE_NAME)
            data_folder = os.path.join(game_path,"data")
            local_config_path = os.path.join(data_folder, "configdata.csv")
            LOCAL_CONFIG_PATH = local_config_path
       
       
       
        # Read username from configdata.csv
       
            with open(LOCAL_CONFIG_PATH) as file:
                    reader = csv.reader(file)
                    last_row = list(reader)[-1]
                    USER_NAME = last_row[0]
 
        if(os.path.exists(APP_INFO_FILE)):
            os.remove(APP_INFO_FILE)
         # Try downloading config file first
        #download_config_file()
        if os.path.exists(LOCAL_CONFIG_PATH):
            if UPLOAD_NEEDED == status:
                logging.info("Upload required. Syncing folders to S3...")
                success = sync_folder_to_s3(data_folder)
                if success:
                    update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME, PLACE)
                    logging.info("Upload complete and status updated.")
                else:
                    logging.error("Upload failed. Status not updated.")
            else:
                logging.info("No upload needed. Exiting.")
    except Exception as e:
        logging.error(f"An error occurred: {e}")
    finally:
        logging.info("Cleaning up lock file.")
        remove_lock_file()
 
 
if __name__ == "__main__":
    main()
 
 