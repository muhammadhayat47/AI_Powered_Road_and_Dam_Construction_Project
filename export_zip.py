"""
Export Script: Packages the Complete FYP Project into a Clean ZIP Archive
BS Computer Science FYP - Zimran Ahmad
"""

import os
import zipfile

EXCLUDE_DIRS = {'.git', '__pycache__', '.pytest_cache', '.vscode', '.idea'}
EXCLUDE_EXTS = {'.pyc', '.pyo', '.tmp', '.log'}


def create_project_zip():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    zip_filename = os.path.join(base_dir, 'AI_Road_Dam_Construction_Project.zip')

    print(f"Creating project ZIP archive at: {zip_filename}...")
    file_count = 0

    with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk(base_dir):
            # Prune excluded directories
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]

            for file in files:
                if file.endswith('.zip') or file in ['export_zip.py']:
                    continue
                ext = os.path.splitext(file)[1].lower()
                if ext in EXCLUDE_EXTS:
                    continue

                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, base_dir)
                zipf.write(full_path, arcname=os.path.join('AI_Road_Dam_Construction_Project', rel_path))
                file_count += 1

    size_mb = os.path.getsize(zip_filename) / (1024 * 1024)
    print(f"Archive successfully created! ({file_count} files, {size_mb:.2f} MB)")
    print(f"ZIP Path: {zip_filename}")
    return zip_filename


if __name__ == '__main__':
    create_project_zip()
