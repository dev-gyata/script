from .celery_app import app
import sys
import os

# Add parent directory to path to import backup_script_1
# This assumes app/tasks.py is one level deep from the root where backup_script_1.py resides
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from backup_script_1 import main as run_backup_script
except ImportError:
    # Fallback if running from root
    from backup_script_1 import main as run_backup_script

@app.task
def run_backup():
    """
    Celery task to run the backup script.
    """
    print("Starting scheduled backup task...")
    try:
        run_backup_script(excel_path_arg='./backups_list.xlsx')
        print("Backup task completed successfully.")
    except Exception as e:
        print(f"Backup task failed: {e}")
        raise e
