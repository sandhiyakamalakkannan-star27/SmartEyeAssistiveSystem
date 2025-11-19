import zipfile
import os

# Path to save the dummy zip
zip_path = os.path.join("assets", "SmartEyeApp.zip")

# Make sure assets folder exists
os.makedirs("assets", exist_ok=True)

# Create a dummy zip file
with zipfile.ZipFile(zip_path, 'w') as zipf:
    # Add a dummy text file inside zip
    zipf.writestr("readme.txt", "This is a dummy SmartEyeApp file for testing download.")

print("Dummy zip created at:", zip_path)
