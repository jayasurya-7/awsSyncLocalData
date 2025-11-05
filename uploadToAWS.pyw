# import csv
# import logging
# import os
# import sys
# import subprocess
# import time
# import threading
# import boto3


# # === Configuration ===
# BUCKET_NAME = 'homerclouds'
# # BUCKET_NAME = 'homer-data'

# UPLOAD_STATUS_FILE = "C:/DeviceSetups/Pluto/uploadStatus.txt"
# APP_INFO_FILE = "C:/AppSetups/Pluto/appInfo.txt"
# LOG_FILE_PATH = "C:/pythonscripts/awsUploaderLog.txt"
# LOCK_FILE_PATH = "C:/pythonscripts/upload.lock"
# UPLOAD_NEEDED = "upload_needed"
# UPLOAD_DONE = "no_upload"
# PROGRESS_FILE_PATH = "C:/DeviceSetups/Pluto/uploadProgress.txt"   # ✅ NEW


# # === Lock Mechanism ===
# def is_another_instance_running():
#     if os.path.exists(LOCK_FILE_PATH):
#         with open(LOCK_FILE_PATH, 'r') as f:
#             try:
#                 pid = int(f.read().strip())
#                 # Try sending signal 0 (just checks if process exists)
#                 os.kill(pid, 0)
#                 return True  # Process exists
#             except (ValueError, OSError):
#                 # ValueError: Not a number
#                 # OSError: No such process
#                 pass
#         # If we're here, the process is dead, remove stale lock
#         os.remove(LOCK_FILE_PATH)
#     return False



# # === Utility ===
# def get_folder_size(folder):
#     total = 0
#     for dirpath, dirnames, filenames in os.walk(folder):
#         for f in filenames:
#             fp = os.path.join(dirpath, f)
#             if os.path.isfile(fp):
#                 total += os.path.getsize(fp)
#     return total

# def write_progress(status, uploaded_mb, total_mb):
#     try:
#         os.makedirs(os.path.dirname(PROGRESS_FILE_PATH), exist_ok=True)  # ensure folder exists
#         percent = (uploaded_mb / total_mb) * 100 if total_mb > 0 else 0
#         with open(PROGRESS_FILE_PATH, 'w', encoding='utf-8') as f:
#             f.write(f"Status:{status},Uploaded:{uploaded_mb:.2f}MB,Total:{total_mb:.2f}MB,Percent:{percent:.2f}%")
#         logging.info(f"✅ Progress file updated: {PROGRESS_FILE_PATH} ({status} {percent:.2f}%)")
#     except Exception as e:
#         logging.error(f"❌ Failed to write progress: {e}")
#         # Debug fallback: write to same directory as script, to confirm permissions
#         try:
#             fallback_path = os.path.join(os.path.dirname(__file__), "uploadProgress_fallback.txt")
#             with open(fallback_path, "w") as f:
#                 f.write(f"Fallback progress write: {status}, {uploaded_mb:.2f}/{total_mb:.2f} MB ({percent:.2f}%)")
#             logging.info(f"⚠️ Wrote fallback progress at: {fallback_path}")
#         except Exception as ex2:
#             logging.error(f"Fallback write also failed: {ex2}")

# # def write_progress(status, uploaded_mb, total_mb):
# #     try:
# #         percent = (uploaded_mb / total_mb) * 100 if total_mb > 0 else 0
# #         with open(PROGRESS_FILE_PATH, 'w') as f:
# #             f.write(f"Status:{status},Uploaded:{uploaded_mb:.2f}MB,Total:{total_mb:.2f}MB,Percent:{percent:.2f}%")
# #     except Exception as e:
# #         logging.error(f"Failed to write progress: {e}")

# def sync_folder_to_s3_with_progress(local_folder):
#     logging.info(f"Starting sync process for folder: {local_folder}")

#     s3 = boto3.client('s3')
#     prefix = f"{PLACE}/{USER_NAME}/{DEVICE_NAME}/"

#     def calculate_upload_size_difference(local_folder, s3_client, bucket_name, prefix):
#         logging.info("Calculating difference between local and S3 folder sizes...")
#         total_to_upload = 0
#         s3_files = {}

#         # Fetch existing S3 files
#         continuation_token = None
#         while True:
#             if continuation_token:
#                 response = s3_client.list_objects_v2(
#                     Bucket=bucket_name, Prefix=prefix, ContinuationToken=continuation_token
#                 )
#             else:
#                 response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)

#             if 'Contents' in response:
#                 for obj in response['Contents']:
#                     key = obj['Key'].replace(prefix, "")
#                     s3_files[key] = obj['Size']
#             if response.get('IsTruncated'):
#                 continuation_token = response['NextContinuationToken']
#             else:
#                 break

#         # Compare local vs S3 files
#         for dirpath, _, filenames in os.walk(local_folder):
#             for f in filenames:
#                 local_fp = os.path.join(dirpath, f)
#                 rel_fp = os.path.relpath(local_fp, local_folder).replace("\\", "/")
#                 if rel_fp not in s3_files:
#                     total_to_upload += os.path.getsize(local_fp)
#                 else:
#                     local_size = os.path.getsize(local_fp)
#                     if local_size != s3_files[rel_fp]:
#                         total_to_upload += local_size  # re-upload changed files

#         logging.info(f"Total upload size difference: {total_to_upload / (1024*1024):.2f} MB")
#         return total_to_upload

#     total_to_upload_bytes = calculate_upload_size_difference(local_folder, s3, BUCKET_NAME, prefix)
#     total_mb = total_to_upload_bytes / (1024 * 1024)
#     write_progress("Starting", 0, total_mb)

#     def get_s3_folder_size():
#         total = 0
#         try:
#             continuation_token = None
#             while True:
#                 if continuation_token:
#                     response = s3.list_objects_v2(
#                         Bucket=BUCKET_NAME, Prefix=prefix, ContinuationToken=continuation_token
#                     )
#                 else:
#                     response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=prefix)
#                 if 'Contents' in response:
#                     total += sum(obj['Size'] for obj in response['Contents'])
#                 if response.get('IsTruncated'):
#                     continuation_token = response['NextContinuationToken']
#                 else:
#                     break
#         except Exception as e:
#             logging.warning(f"Could not fetch S3 folder size: {e}")
#         return total

#     s3_bytes_before = get_s3_folder_size()
#     logging.info(f"S3 folder size before upload: {s3_bytes_before / (1024*1024):.2f} MB")

#     command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{prefix} --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'
#     logging.info(f"Running command: {command}")

#     process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

#     def monitor_progress():
#         logging.info("Monitoring upload progress...")
#         last_uploaded_mb = 0
#         stable_count = 0  # how many times the upload value hasn't changed

#         while process.poll() is None:
#             time.sleep(5)
#             s3_bytes_now = get_s3_folder_size()
#             uploaded_bytes = max(0, s3_bytes_now - s3_bytes_before)
#             uploaded_mb = uploaded_bytes / (1024 * 1024)

#             percent = (uploaded_mb / total_mb) * 100 if total_mb > 0 else 0

#             write_progress("Uploading", uploaded_mb, total_mb)
#             logging.info(f"Progress Update: Uploaded {uploaded_mb:.2f}/{total_mb:.2f} MB ({percent:.2f}%)")

#             # ✅ If it reaches or exceeds 99.97%, assume upload done
#             if percent >= 99.96:
#                 logging.info("Upload reached 99.96%, marking as completed.")
#                 write_progress("Done", uploaded_mb, total_mb)
#                 return

#             # Detect if progress stuck (no change for 3 intervals)
#             if abs(uploaded_mb - last_uploaded_mb) < 0.01:
#                 stable_count += 1
#             else:
#                 stable_count = 0

#             last_uploaded_mb = uploaded_mb

#         # Final check after process ends
#         s3_bytes_after = get_s3_folder_size()
#         uploaded_bytes = max(0, s3_bytes_after - s3_bytes_before)
#         uploaded_mb = uploaded_bytes / (1024 * 1024)
#         write_progress("Done", uploaded_mb, total_mb)
#         # update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME, PLACE)
#         logging.info(f"Upload completed. Total uploaded: {uploaded_mb:.2f}/{total_mb:.2f} MB and status set to DONE.")

#     monitor_thread = threading.Thread(target=monitor_progress, daemon=True)
#     monitor_thread.start()

#     process.wait()
#     monitor_thread.join(timeout=5)
#     logging.info("AWS sync process finished successfully.")


# def get_uploaded_size_estimate(local_folder):
#     """
#     Estimate how much has been uploaded by checking file timestamps.
#     You could improve this by reading aws s3 ls results if needed.
#     """
#     uploaded = 0
#     for dirpath, dirnames, filenames in os.walk(local_folder):
#         for f in filenames:
#             fp = os.path.join(dirpath, f)
#             uploaded += os.path.getsize(fp)
#     return uploaded



# def create_lock_file():
#     with open(LOCK_FILE_PATH, 'w') as f:
#         f.write(str(os.getpid()))

# def remove_lock_file():
#     if os.path.exists(LOCK_FILE_PATH):
#         os.remove(LOCK_FILE_PATH)


# # === Logging Setup ===
# def initialize_logging():
#     logging.basicConfig(
#         filename=LOG_FILE_PATH,
#         level=logging.INFO,
#         format="%(asctime)s - %(levelname)s - %(message)s",
#         datefmt="%Y-%m-%d %H:%M:%S"
#     )

# # === Upload Status Handling ===
# def read_upload_status(filepath):
#     if os.path.exists(filepath):
#         with open(filepath, mode="r") as file:
#             parts = file.read().split(",")
#             if len(parts) >= 3:
#                 return parts[0], parts[1], parts[2],parts[3],parts[4]  # game_path, status, device_name,userid,device_location
#     logging.error("Upload status file not found or invalid.")
#     return None, None, None
# def read_app_info(filepath):
#     if os.path.exists(filepath):
#         with open(filepath, mode="r") as file:
#             parts = file.read().split(",")
#             if len(parts) >= 2:
#                 return parts[0], parts[1], parts[2],parts[3]  # game_path, id,device_location,devicename
#     logging.error("Upload status file not found or invalid.")
#     return None, None, None
# def update_upload_status(filepath, game_path, status, device_name, user_name,device_location):
#     try:
#         with open(filepath, mode="w") as file:
#             file.write(f"{game_path},{status},{device_name},{user_name},{device_location}")
#     except Exception as e:
#         logging.error(f"Failed to update upload status: {e}")


# # === AWS Upload Functions ===
# def run_command(command):
#     logging.info(f"Executing command: {command}")
#     result = subprocess.run(command, shell=True, capture_output=True, text=True)
    
#     if result.stdout:
#         print("success...!")
#         logging.info("Output:\n" + result.stdout)
#     if result.stderr:
#         stderr = result.stderr.lower()
        
#         logging.warning("Errors:\n" + result.stderr)
#         ## for unity purpose
#         if "could not connect to the endpoint url" in stderr:
#             print("ENDPOINT_ERROR - check Internet connection")  # Could not connect to S3
#         if "404" in stderr or "not found" in stderr:
            
#             print("NOTFOUND Check ID or Place,[Waiting.. to upate form clinician]")
#         elif "ssl" in stderr or "certificate" in stderr:
#             print("SSL_ERROR - check Internet connection")  # Unity can handle this as a network issue  
#         else:
#             print("ERROR")  # Other generic errors
#             # upload_config_file()
#     else:
#         logging.info("Command completed successfully.")

# def upload_config_file():
#     command = f'aws s3 cp "{LOCAL_CONFIG_PATH}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv'
#     run_command(command)

# def download_config_file():
#     command = f'aws s3 cp s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv "{LOCAL_CONFIG_PATH}"'
#     run_command(command)

# def sync_folder_to_s3(local_folder):
#     command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/ --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'

#     run_command(command)


# # === Main Execution ===
# def main():
#     if is_another_instance_running():
#         print("Another instance is already running. Exiting.")
#         logging.info("Another instance is already running. Exiting.")
#         sys.exit(0)

#     create_lock_file()
#     initialize_logging()

#     try:
#         global USER_NAME, DEVICE_NAME, LOCAL_CONFIG_PATH,PLACE,status
#         if os.path.exists(APP_INFO_FILE):
#             game_path,id,place,device_name= read_app_info(APP_INFO_FILE)
#             DEVICE_NAME = device_name
#             PLACE = place
#             USER_NAME = id
#             data_folder = os.path.join(game_path,USER_NAME,"data")
#             local_config_path = os.path.join(data_folder, "configdata.csv")
#             LOCAL_CONFIG_PATH = local_config_path
#         if os.path.exists(UPLOAD_STATUS_FILE) and not os.path.exists(APP_INFO_FILE):
#             game_path,status,device_name,USER_NAME,place= read_upload_status(UPLOAD_STATUS_FILE)
#             if not game_path or not status:
#                 sys.exit(1)
            
#             DEVICE_NAME = device_name
#             PLACE = place
#             logging.info("Script started for user: %s, device: %s", USER_NAME, DEVICE_NAME)
#             data_folder = os.path.join(game_path,"data")
#             local_config_path = os.path.join(data_folder, "configdata.csv")
#             LOCAL_CONFIG_PATH = local_config_path
       
       
       
#         # Read username from configdata.csv
        
#             with open(LOCAL_CONFIG_PATH) as file:
#                     reader = csv.reader(file)
#                     last_row = list(reader)[-1]
#                     USER_NAME = last_row[2]

#         if(os.path.exists(APP_INFO_FILE)):
#             os.remove(APP_INFO_FILE)
#          # Try downloading config file first
#         download_config_file()
#         if os.path.exists(LOCAL_CONFIG_PATH):
#             if UPLOAD_NEEDED == status:
#                 logging.info("Upload required. Syncing folder to S3...")
#                 # sync_folder_to_s3(data_folder)
#                 sync_folder_to_s3_with_progress(data_folder)
#                 update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME,PLACE)
#                 logging.info("Upload complete and status updated.")
#             else:
#                 logging.info("No upload needed. Exiting.")
#     except Exception as e:
#         logging.error(f"An error occurred: {e}")
#     finally:
#         logging.info("Cleaning up lock file.")
#         remove_lock_file()


# if __name__ == "__main__":
#     main()





































# import csv
# import logging
# import os
# import sys
# import subprocess
# import time
# import threading
# import boto3

# # === Configuration ===
# BUCKET_NAME = 'homerclouds'

# UPLOAD_STATUS_FILE = "C:/DeviceSetups/Pluto/uploadStatus.txt"
# APP_INFO_FILE = "C:/AppSetups/Pluto/appInfo.txt"
# LOG_FILE_PATH = "C:/pythonscripts/awsUploaderLog.txt"
# LOCK_FILE_PATH = "C:/pythonscripts/upload.lock"
# UPLOAD_NEEDED = "upload_needed"
# UPLOAD_DONE = "no_upload"   # keep as-is to match Unity expectation
# PROGRESS_FILE_PATH = "C:/DeviceSetups/Pluto/uploadProgress.txt"


# # === Lock Mechanism ===
# def is_another_instance_running():
#     if os.path.exists(LOCK_FILE_PATH):
#         try:
#             with open(LOCK_FILE_PATH, 'r') as f:
#                 pid_str = f.read().strip()
#                 pid = int(pid_str)
#             # If process exists, return True
#             try:
#                 os.kill(pid, 0)
#                 return True
#             except OSError:
#                 # Process does not exist
#                 pass
#         except Exception:
#             # Any problem reading pid — remove stale lock
#             try:
#                 os.remove(LOCK_FILE_PATH)
#             except Exception:
#                 pass
#     return False


# def create_lock_file():
#     try:
#         with open(LOCK_FILE_PATH, 'w') as f:
#             f.write(str(os.getpid()))
#         logging.info(f"Lock file created: {LOCK_FILE_PATH} (pid {os.getpid()})")
#     except Exception as e:
#         logging.error(f"Failed to create lock file: {e}")


# def remove_lock_file():
#     try:
#         if os.path.exists(LOCK_FILE_PATH):
#             os.remove(LOCK_FILE_PATH)
#             logging.info(f"Lock file removed: {LOCK_FILE_PATH}")
#     except Exception as e:
#         logging.error(f"Failed to remove lock file: {e}")


# # === Utility ===
# def get_folder_size(folder):
#     total = 0
#     for dirpath, dirnames, filenames in os.walk(folder):
#         for f in filenames:
#             fp = os.path.join(dirpath, f)
#             if os.path.isfile(fp):
#                 try:
#                     total += os.path.getsize(fp)
#                 except Exception:
#                     pass
#     return total


# def write_progress(status, uploaded_mb, total_mb):
#     try:
#         os.makedirs(os.path.dirname(PROGRESS_FILE_PATH), exist_ok=True)  # ensure folder exists
#         percent = (uploaded_mb / total_mb) * 100 if total_mb > 0 else 0
#         with open(PROGRESS_FILE_PATH, 'w', encoding='utf-8') as f:
#             # f.write(f"Status:{status},Uploaded:{uploaded_mb:.2f}MB,Total:{total_mb:.2f}MB,Percent:{percent:.2f}%")
#             f.write(f"Percent:{percent:.2f}%")

#             f.flush()
#             try:
#                 os.fsync(f.fileno())
#             except Exception:
#                 pass
#         logging.info(f"✅ Progress file updated: {PROGRESS_FILE_PATH} ({status} {percent:.2f}%)")
#     except Exception as e:
#         logging.error(f"❌ Failed to write progress: {e}")
#         # fallback to script folder
#         try:
#             fallback_path = os.path.join(os.path.dirname(__file__), "uploadProgress_fallback.txt")
#             with open(fallback_path, "w", encoding='utf-8') as f:
#                 f.write(f"Fallback progress write: {status}, {uploaded_mb:.2f}/{total_mb:.2f} MB ({percent:.2f}%)")
#                 f.flush()
#                 try:
#                     os.fsync(f.fileno())
#                 except Exception:
#                     pass
#             logging.info(f"⚠️ Wrote fallback progress at: {fallback_path}")
#         except Exception as ex2:
#             logging.error(f"Fallback write also failed: {ex2}")


# def update_upload_status(filepath, game_path, status, device_name, user_name, device_location):
#     """
#     Write the upload status token to UPLOAD_STATUS_FILE.
#     We flush+fsync to make the change visible to Unity immediately.
#     """
#     try:
#         os.makedirs(os.path.dirname(filepath), exist_ok=True)
#         with open(filepath, mode="w", encoding='utf-8') as file:
#             file.write(f"{game_path},{status},{device_name},{user_name},{device_location}")
#             file.flush()
#             try:
#                 os.fsync(file.fileno())
#             except Exception:
#                 pass
#         logging.info(f"Upload status updated: {filepath} -> {status}")
#     except Exception as e:
#         logging.error(f"Failed to update upload status: {e}")


# # === Upload logic (improved) ===
# def sync_folder_to_s3_with_progress(local_folder, game_path):
#     """
#     Uploads local_folder to S3 and updates progress file.
#     Returns True if upload considered successful, False otherwise.
#     """
#     logging.info(f"Starting sync process for folder: {local_folder}")

#     s3 = boto3.client('s3')
#     prefix = f"{PLACE}/{USER_NAME}/{DEVICE_NAME}/"

#     def calculate_upload_size_difference(local_folder, s3_client, bucket_name, prefix):
#         logging.info("Calculating difference between local and S3 folder sizes...")
#         total_to_upload = 0
#         s3_files = {}

#         continuation_token = None
#         while True:
#             if continuation_token:
#                 response = s3_client.list_objects_v2(
#                     Bucket=bucket_name, Prefix=prefix, ContinuationToken=continuation_token
#                 )
#             else:
#                 response = s3_client.list_objects_v2(Bucket=bucket_name, Prefix=prefix)
#             if 'Contents' in response:
#                 for obj in response['Contents']:
#                     key = obj['Key'].replace(prefix, "", 1)
#                     s3_files[key] = obj['Size']
#             if response.get('IsTruncated'):
#                 continuation_token = response['NextContinuationToken']
#             else:
#                 break

#         for dirpath, _, filenames in os.walk(local_folder):
#             for f in filenames:
#                 local_fp = os.path.join(dirpath, f)
#                 rel_fp = os.path.relpath(local_fp, local_folder).replace("\\", "/")
#                 try:
#                     local_size = os.path.getsize(local_fp)
#                 except Exception:
#                     local_size = 0
#                 if rel_fp not in s3_files:
#                     total_to_upload += local_size
#                 else:
#                     if local_size != s3_files[rel_fp]:
#                         total_to_upload += local_size

#         logging.info(f"Total upload size difference: {total_to_upload / (1024*1024):.2f} MB")
#         return total_to_upload

#     try:
#         total_to_upload_bytes = calculate_upload_size_difference(local_folder, s3, BUCKET_NAME, prefix)
#         total_mb = total_to_upload_bytes / (1024 * 1024)
#         write_progress("Starting", 0, total_mb)

#         def get_s3_folder_size():
#             total = 0
#             try:
#                 continuation_token = None
#                 while True:
#                     if continuation_token:
#                         response = s3.list_objects_v2(
#                             Bucket=BUCKET_NAME, Prefix=prefix, ContinuationToken=continuation_token
#                         )
#                     else:
#                         response = s3.list_objects_v2(Bucket=BUCKET_NAME, Prefix=prefix)
#                     if 'Contents' in response:
#                         total += sum(obj['Size'] for obj in response['Contents'])
#                     if response.get('IsTruncated'):
#                         continuation_token = response['NextContinuationToken']
#                     else:
#                         break
#             except Exception as e:
#                 logging.warning(f"Could not fetch S3 folder size: {e}")
#             return total

#         s3_bytes_before = get_s3_folder_size()
#         logging.info(f"S3 folder size before upload: {s3_bytes_before / (1024*1024):.2f} MB")

#         command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{prefix} --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'
#         logging.info(f"Running command: {command}")

#         process = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

#         def monitor_progress():
#             logging.info("Monitoring upload progress...")
#             last_uploaded_mb = 0
#             stable_count = 0

#             while process.poll() is None:
#                 time.sleep(5)
#                 s3_bytes_now = get_s3_folder_size()
#                 uploaded_bytes = max(0, s3_bytes_now - s3_bytes_before)
#                 uploaded_mb = uploaded_bytes / (1024 * 1024)
#                 percent = (uploaded_mb / total_mb) * 100 if total_mb > 0 else 0

#                 write_progress("Uploading", uploaded_mb, total_mb)
#                 logging.info(f"Progress Update: Uploaded {uploaded_mb:.2f}/{total_mb:.2f} MB ({percent:.2f}%)")

#                 # If it reaches or exceeds 99.96%, mark done (simple rule you requested)
#                 if total_mb > 0 and percent >= 99.96:
#                     logging.info("Upload reached threshold (>=99.96%). Marking as completed.")
#                     write_progress("Done", uploaded_mb, total_mb)
#                     try:
#                         # Ensure upload status file is updated for Unity
#                         update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME, PLACE)
#                     except Exception as e:
#                         logging.error(f"Failed to update upload status during monitor: {e}")
#                     return

#                 if abs(uploaded_mb - last_uploaded_mb) < 0.01:
#                     stable_count += 1
#                 else:
#                     stable_count = 0

#                 last_uploaded_mb = uploaded_mb

#             # After process exits, do final check
#             s3_bytes_after = get_s3_folder_size()
#             uploaded_bytes = max(0, s3_bytes_after - s3_bytes_before)
#             uploaded_mb = uploaded_bytes / (1024 * 1024)
#             write_progress("Done", uploaded_mb, total_mb)

#             try:
#                 update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME, PLACE)
#             except Exception as e:
#                 logging.error(f"Failed to update upload status after process end: {e}")

#             logging.info(f"Upload completed. Total uploaded: {uploaded_mb:.2f}/{total_mb:.2f} MB and status set to DONE.")

#         monitor_thread = threading.Thread(target=monitor_progress, daemon=True)
#         monitor_thread.start()

#         try:
#             # Wait for process (cap with timeout to avoid infinite hang)
#             process.wait(timeout=600)  # 10 minutes; adjust as needed
#         except subprocess.TimeoutExpired:
#             logging.warning("AWS sync process timeout expired; terminating process.")
#             try:
#                 process.terminate()
#             except Exception as e:
#                 logging.error(f"Failed to terminate aws process: {e}")

#         # give monitor thread short time to finish
#         monitor_thread.join(timeout=10)

#         # final verification
#         s3_bytes_final = get_s3_folder_size()
#         uploaded_final_mb = max(0, s3_bytes_final - s3_bytes_before) / (1024 * 1024)
#         write_progress("Done", uploaded_final_mb, total_mb)

#         # if no total to upload, treat as success
#         if total_mb == 0:
#             return True
#         # consider success when >= 99% uploaded
#         return uploaded_final_mb >= total_mb * 0.99

#     except Exception as e:
#         logging.error(f"Exception in sync_folder_to_s3_with_progress: {e}", exc_info=True)
#         return False


# # === Logging Setup ===
# def initialize_logging():
#     os.makedirs(os.path.dirname(LOG_FILE_PATH), exist_ok=True)
#     logging.basicConfig(
#         filename=LOG_FILE_PATH,
#         level=logging.INFO,
#         format="%(asctime)s - %(levelname)s - %(message)s",
#         datefmt="%Y-%m-%d %H:%M:%S"
#     )


# # === Upload Status Handling ===
# def read_upload_status(filepath):
#     if os.path.exists(filepath):
#         with open(filepath, mode="r", encoding='utf-8') as file:
#             parts = file.read().split(",")
#             if len(parts) >= 3:
#                 return parts[0], parts[1], parts[2], parts[3], parts[4]
#     logging.error("Upload status file not found or invalid.")
#     return None, None, None, None, None


# def read_app_info(filepath):
#     if os.path.exists(filepath):
#         with open(filepath, mode="r", encoding='utf-8') as file:
#             parts = file.read().split(",")
#             if len(parts) >= 2:
#                 return parts[0], parts[1], parts[2], parts[3]
#     logging.error("App info file not found or invalid.")
#     return None, None, None, None


# # === AWS Upload Functions ===
# def run_command(command):
#     logging.info(f"Executing command: {command}")
#     result = subprocess.run(command, shell=True, capture_output=True, text=True)
    
#     if result.stdout:
#         print("success...!")
#         logging.info("Output:\n" + result.stdout)
#     if result.stderr:
#         stderr = result.stderr.lower()
        
#         logging.warning("Errors:\n" + result.stderr)
#         ## for unity purpose
#         if "could not connect to the endpoint url" in stderr:
#             print("ENDPOINT_ERROR - check Internet connection")  # Could not connect to S3
#         if "404" in stderr or "not found" in stderr:
            
#             print("NOTFOUND Check ID or Place,[Waiting.. to upate form clinician]")
#         elif "ssl" in stderr or "certificate" in stderr:
#             print("SSL_ERROR - check Internet connection")  # Unity can handle this as a network issue  
#         else:
#             print("ERROR")  # Other generic errors
#             # upload_config_file()
#     else:
#         logging.info("Command completed successfully.")
# def upload_config_file():
#     command = f'aws s3 cp "{LOCAL_CONFIG_PATH}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv'
#     run_command(command)

# def download_config_file():
#     command = f'aws s3 cp s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv "{LOCAL_CONFIG_PATH}"'
#     run_command(command)

# def sync_folder_to_s3(local_folder):
#     command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/ --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'

#     run_command(command)
# # def download_config_file():
# #     command = f'aws s3 cp s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv "{LOCAL_CONFIG_PATH}"'
# #     run_command(command)
# # === Main Execution ===
# def main():
#     # initialize logging BEFORE creating lock file so we can log locking steps
#     initialize_logging()
#     logging.info("=== AWS Upload Script Started ===")

#     if is_another_instance_running():
#         logging.info("Another instance is already running. Exiting.")
#         sys.exit(0)

#     create_lock_file()

#     try:
#         global USER_NAME, DEVICE_NAME, LOCAL_CONFIG_PATH, PLACE, status
#         game_path = None
#         USER_NAME = None
#         DEVICE_NAME = None
#         PLACE = None
#         status = None
#         LOCAL_CONFIG_PATH = None

#         if os.path.exists(APP_INFO_FILE):
#             game_path, id_, place, device_name = read_app_info(APP_INFO_FILE)
#             DEVICE_NAME = device_name
#             PLACE = place
#             USER_NAME = id_
#             data_folder = os.path.join(game_path, USER_NAME, "data")
#             LOCAL_CONFIG_PATH = os.path.join(data_folder, "configdata.csv")

#         if os.path.exists(UPLOAD_STATUS_FILE) and not os.path.exists(APP_INFO_FILE):
#             game_path, status, device_name, USER_NAME, PLACE = read_upload_status(UPLOAD_STATUS_FILE)
#             if not game_path or not status:
#                 logging.error("Invalid uploadStatus contents; exiting.")
#                 sys.exit(1)
#             DEVICE_NAME = device_name
#             logging.info("Script started for user: %s, device: %s", USER_NAME, DEVICE_NAME)
#             data_folder = os.path.join(game_path, "data")
#             LOCAL_CONFIG_PATH = os.path.join(data_folder, "configdata.csv")

#             # read username from configdata.csv (if exists)
#             try:
#                 if os.path.exists(LOCAL_CONFIG_PATH):
#                     with open(LOCAL_CONFIG_PATH, encoding='utf-8') as file:
#                         reader = csv.reader(file)
#                         last_row = list(reader)[-1]
#                         USER_NAME = last_row[2]
#             except Exception as e:
#                 logging.warning(f"Could not read user name from config: {e}")

#         # cleanup app info if present
#         if os.path.exists(APP_INFO_FILE):
#             try:
#                 os.remove(APP_INFO_FILE)
#             except Exception:
#                 pass

#         # Try downloading config file first
#         if USER_NAME and DEVICE_NAME and PLACE:
#             download_config_file()
#         else:
#             logging.warning("USER_NAME or DEVICE_NAME or PLACE not set; skipping download_config_file.")

#         if LOCAL_CONFIG_PATH and os.path.exists(LOCAL_CONFIG_PATH):
#             if UPLOAD_NEEDED == status:
#                 logging.info("Upload required. Syncing folder to S3...")
#                 success = sync_folder_to_s3_with_progress(os.path.join(game_path, "data"), game_path)
#                 if success:
#                     update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME, PLACE)
#                     logging.info("Upload complete and status updated.")
#                 else:
#                     logging.error("Upload did not complete successfully; keeping status as upload_needed.")
#             else:
#                 logging.info("No upload needed. Exiting.")
#         else:
#             logging.warning("LOCAL_CONFIG_PATH not found; nothing to upload.")

#     except Exception as e:
#         logging.error(f"An error occurred: {e}", exc_info=True)
#     finally:
#         os.makedirs(os.path.dirname(PROGRESS_FILE_PATH), exist_ok=True)  # ensure folder exists
#         with open(PROGRESS_FILE_PATH, 'w', encoding='utf-8') as f:
#             # f.write(f"Status:{status},Uploaded:{uploaded_mb:.2f}MB,Total:{total_mb:.2f}MB,Percent:{percent:.2f}%")
#             f.write(f"Percent:0%")

#             f.flush()
#             try:
#                 os.fsync(f.fileno())
#             except Exception:
#                 pass
#         logging.info(f"✅ Progress file updated: {PROGRESS_FILE_PATH} ({status}%)")
#         logging.info("Cleaning up lock file.")
#         remove_lock_file()
#         logging.info("=== AWS Upload Script Finished ===")


# if __name__ == "__main__":
#     main()



import csv
import logging
import os
import sys
import subprocess
import psutil
 
 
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
def run_command(command,total_files=0):
    

    logging.info(f"Executing command: {command}")
    process = subprocess.Popen(
        command,
        shell=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
 
    # total_files = 0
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
    else:
        logging.error(f"Command failed with return code {process.returncode}")
        print("ERROR", flush=True)
 
def upload_config_file():
    command = f'aws s3 cp "{LOCAL_CONFIG_PATH}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv'
    run_command(command)
 
def download_config_file():
    command = f'aws s3 cp s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/configdata.csv "{LOCAL_CONFIG_PATH}"'
    run_command(command)
 
def sync_folder_to_s3(local_folder):
    command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/ --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'
    global total_files
    total_files= count_files_to_sync(local_folder)
    print("COMMAND:uploading....",flush=True)
    print(f"TOTAL_FILES:{total_files}", flush=True)  # For Unity to read if needed
    # command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/ --exact-timestamps --exclude "configdata.csv" --exclude "*.meta"'
    run_command(command,total_files)
 
def count_files_to_sync(local_folder):
    print("COMMAND:Counting....",flush=True)
    command = f'aws s3 sync "{local_folder}" s3://{BUCKET_NAME}/{PLACE}/{USER_NAME}/{DEVICE_NAME}/ --dryrun --exclude "configdata.csv" --exclude "*.meta"'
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
                    USER_NAME = last_row[2]
 
        if(os.path.exists(APP_INFO_FILE)):
            os.remove(APP_INFO_FILE)
         # Try downloading config file first
        download_config_file()
        if os.path.exists(LOCAL_CONFIG_PATH):
            if UPLOAD_NEEDED == status:
                logging.info("Upload required. Syncing folder to S3...")
                sync_folder_to_s3(data_folder)
                update_upload_status(UPLOAD_STATUS_FILE, game_path, UPLOAD_DONE, DEVICE_NAME, USER_NAME,PLACE)
                logging.info("Upload complete and status updated.")
            else:
                logging.info("No upload needed. Exiting.")
    except Exception as e:
        logging.error(f"An error occurred: {e}")
    finally:
        logging.info("Cleaning up lock file.")
        remove_lock_file()
 
 
if __name__ == "__main__":
    main()
 
 