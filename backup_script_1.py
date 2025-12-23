import pandas as pd
import os
import datetime as dt
import time
import math
import sys
import requests
import geopandas as gpd
from pathlib import Path
import shutil
import json
from pathlib import Path
import dotenv

dotenv.load_dotenv()


# ... (imports remain the same)

# Configuration
AGOL_USERNAME = os.environ.get('AGOL_USERNAME')
AGOL_PASSWORD = os.environ.get('AGOL_PASSWORD')
AGOL_ORG_URL = os.environ.get('AGOL_ORG_URL', 'https://www.arcgis.com')

# Global variable for log file path, to be set in main
log_file_path = None

def write_log(message):
    """Appends message to log file and displays it."""
    if log_file_path:
        os.makedirs(os.path.dirname(log_file_path), exist_ok=True)
        with open(log_file_path, "a") as log:
            log.write(f"\n{message}")
    print(message)

def get_agol_token():
    """Authenticate with ArcGIS Online and get token."""
    if not AGOL_USERNAME or not AGOL_PASSWORD:
        write_log("ERROR: Set AGOL_USERNAME and AGOL_PASSWORD environment variables")
        sys.exit(1)
    
    token_url = f"{AGOL_ORG_URL}/sharing/rest/generateToken"
    params = {
        'username': AGOL_USERNAME,
        'password': AGOL_PASSWORD,
        'referer': AGOL_ORG_URL,
        'f': 'json'
    }
    
    try:
        response = requests.post(token_url, data=params)
        token_data = response.json()
        
        if 'token' in token_data:
            write_log(f"Logged into {AGOL_ORG_URL} as {AGOL_USERNAME}")
            return token_data['token']
        else:
            write_log(f"Authentication failed: {token_data.get('error', {}).get('message', 'Unknown error')}")
            sys.exit(1)
    except Exception as e:
        write_log(f"Error authenticating: {e}")
        sys.exit(1)

def download_feature_layer(layer_url, output_path, token):
    """Download feature layer as GeoJSON and convert to shapefile."""
    query_url = f"{layer_url}/query"
    params = {
        'where': '1=1',
        'outFields': '*',
        'returnGeometry': 'true',
        'f': 'geojson',
        'token': token
    }
    
    try:
        response = requests.get(query_url, params=params)
        geojson_data = response.json()
        
        # Convert to GeoDataFrame and save
        if 'features' in geojson_data and len(geojson_data['features']) > 0:
            gdf = gpd.GeoDataFrame.from_features(geojson_data['features'])
            
            # Set CRS if available
            if 'crs' in geojson_data:
                gdf.set_crs(geojson_data['crs'], inplace=True)
            
            gdf.to_file(output_path, driver='ESRI Shapefile')
            return True
        else:
            write_log(f"    No features found in layer")
            return False
            
    except Exception as e:
        write_log(f"    Error downloading layer: {e}")
        return False

def get_layer_info(layer_id, token):
    """Get layer information from ArcGIS Online."""
    item_url = f"{AGOL_ORG_URL}/sharing/rest/content/items/{layer_id}"
    params = {'f': 'json', 'token': token}
    
    try:
        response = requests.get(item_url, params=params)
        item_data = response.json()
        
        if 'error' in item_data:
            return None
        
        return item_data
    except Exception as e:
        write_log(f"Error getting layer info: {e}")
        return None

def get_service_layers(service_url, token):
    """Get all layers from a feature service."""
    params = {'f': 'json', 'token': token}
    
    try:
        response = requests.get(service_url, params=params)
        service_data = response.json()
        
        layers = []
        if 'layers' in service_data:
            layers.extend(service_data['layers'])
        if 'tables' in service_data:
            layers.extend(service_data['tables'])
            
        return layers
    except Exception as e:
        write_log(f"Error getting service layers: {e}")
        return []

def folder_size(folder_path):
    """Calculate total folder size."""
    total_size = 0
    for root, dirs, files in os.walk(folder_path):
        for file in files:
            total_size += os.path.getsize(os.path.join(root, file))
    size_gb = total_size / (1024 ** 3)
    size_mb = total_size / (1024 ** 2)
    return size_gb, size_mb

def normalize(name):
    """Normalize file names for comparison."""
    return name.lower().replace("\\", "/")

def count_features_in_shapefile(shp_path):
    """Count features in a shapefile."""
    try:
        gdf = gpd.read_file(shp_path)
        return len(gdf)
    except:
        return 0

def read_backup_folder(backup_path):
    """Read all shapefiles from backup folder."""
    features = {}
    
    for root, dirs, files in os.walk(backup_path):
        for file in files:
            if file.endswith('.shp'):
                shp_path = os.path.join(root, file)
                feature_name = normalize(os.path.splitext(file)[0])
                count = count_features_in_shapefile(shp_path)
                features[feature_name] = {
                    'path': shp_path,
                    'count': count
                }
    
    return features

def main(excel_path_arg=None, root_dir_arg='/data/ArcGIS_Online'):
    global log_file_path
    
    start = time.time()
    
    # Create version number and start time
    version = "_" + dt.datetime.today().strftime('%Y_%m_%d')
    start_time = time.strftime("%H")
    
    root_dir = root_dir_arg
    
    # Log file path
    log_file_path = os.path.join(root_dir, f'Backups/Text_Logs/backuplog{version}_{start_time}.txt')
    
    print(f"Backup log: {log_file_path}")
    
    # Input error spreadsheet
    if excel_path_arg:
        excel_path = excel_path_arg
    else:
        input_error_report = sys.argv[1] if len(sys.argv) > 1 else None
        
        if not input_error_report:
            # excel_path = os.path.join(root_dir, 'Backups/Backups_List.xlsx')
            excel_path = './backups_list.xlsx'
        elif not input_error_report.endswith(".xlsx"):
            print("Input file must be an .xlsx Excel file.")
            sys.exit(1)
        else:
            excel_path = input_error_report
            
    token = get_agol_token()
    
    # Output folder setup
    today = dt.datetime.today()
    output_folder = os.path.join(root_dir, today.strftime("%B") + f"_{today.year}")
    
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)
    
    # Load Excel file and get sheet names
    xls = pd.ExcelFile(excel_path)
    sheet_names = [sheet for sheet in xls.sheet_names]
    
    # Columns to extract from each sheet
    search_columns = ['Dataset', 'Layer ID']
    sheets_data = {}
    
    # Initialize cumulative error files
    all_err_dic = {}
    duplicate_check = []
    
    # Extract data from each sheet
    for sheet in sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet, usecols=search_columns)
        sheets_data[sheet] = df.to_dict(orient='records')
        
    # Process each backup category
    for sheet_name in sheet_names:
        write_log(f"\n\n\nStarting the {sheet_name} backups")
        data = sheets_data[sheet_name]
        total_layers = len(data)
        write_log(f"There are {total_layers} {sheet_name} Layers")
    
        layer_count = 1
        error_count = 0
        error_list = []
    
        for row in data:
            dataset_name = row['Dataset']
            layer_id = row['Layer ID']
            
            if layer_id in duplicate_check:
                error_count += 1
                error_list.append(dataset_name)
                all_err_dic[(dataset_name, layer_id, "Duplicate Dataset")] = 1
                write_log(f"Duplicate dataset detected (Name: {dataset_name}, ID: {layer_id})")
            else:
                duplicate_check.append(layer_id)
                write_log(f"Now backing up {dataset_name}...")
    
                item_info = None
                sub_count = 0
                
                try:
                    item_info = get_layer_info(layer_id, token)
                    
                    if item_info is None:
                        raise Exception(f"Could not find item with ID: {layer_id}")
                    
                    item_title = item_info.get('title', dataset_name)
                    export_name = item_title.replace(" ", "_") + version
                    layer_folder = os.path.join(output_folder, export_name)
                    
                    if not os.path.exists(layer_folder):
                        os.makedirs(layer_folder)
    
                    write_log(f"\nStarting {item_title} ({layer_count} / {total_layers})")
                    
                    # Get service URL
                    service_url = item_info.get('url')
                    
                    if not service_url:
                        raise Exception("No service URL found for item")
                    
                    # Get all sublayers
                    sublayers = get_service_layers(service_url, token)
                    write_log(f"    There are {len(sublayers)} sublayers")
    
                    for sub_count, sublayer in enumerate(sublayers, start=1):
                        sublayer_name = sublayer.get('name', f'layer_{sublayer["id"]}')
                        sublayer_url = f"{service_url}/{sublayer['id']}"
                        
                        write_log(f"{layer_count}.{sub_count}   Backing up sublayer {sublayer_name}")
                        
                        # Clean sublayer name for filename
                        clean_name = sublayer_name.replace(" ", "_").replace("/", "_")
                        output_shp = os.path.join(layer_folder, f"{clean_name}.shp")
                        
                        success = download_feature_layer(sublayer_url, output_shp, token)
                        
                        if not success:
                            write_log(f"    Warning: No data downloaded for {sublayer_name}")
    
                except Exception as e:
                    error_count += 1
                    dataset_for_log = item_info.get('title') if item_info else dataset_name
                    all_err_dic[(dataset_for_log, layer_id, str(e))] = sub_count
                    write_log(f"{layer_count}.{sub_count}   Failed to backup layer {dataset_for_log} (ID: {layer_id})")
                    write_log(f" ****** An error occurred: {str(e)} ******")
                    error_list.append(dataset_for_log)
    
                write_log(f"{layer_count}   {(item_info.get('title') if item_info else dataset_name)} download finished")
                layer_count += 1
    
        if error_count > 0:
            write_log(f"\n{error_count} error(s) occurred when backing up the {sheet_name} datasets")
            for failed in error_list:
                write_log(f"{failed} failed to download")
    
            # Generate error report
            e_names_l = []
            e_ids_l = []
            sub_no_l = []
            e_code_l = []
            errors = list(all_err_dic.keys())
            
            for e_n, e_ids, ecode in errors:
                subno = all_err_dic[(e_n, e_ids, ecode)]
                e_names_l.append(e_n)
                e_ids_l.append(e_ids)
                e_code_l.append(ecode)
                sub_no_l.append(subno)
                
            error_df = pd.DataFrame({
                'Dataset': e_names_l,
                'Layer ID': e_ids_l,
                'Sub Layer No': sub_no_l,
                'Error code': e_code_l
            })
            
            error_log_dir = os.path.join(root_dir, f'Backups/Backup_Error_Log/Error_Log{version}_{start_time}.xlsx')
            os.makedirs(os.path.dirname(error_log_dir), exist_ok=True)
            error_df.to_excel(error_log_dir, sheet_name="Error List", index=False)
            write_log(f"########## Error list: {error_log_dir} ##########")
        else:
            write_log(f"\nThere were {error_count} errors, high five ( ^_^)/\(^_^ )!")
    
    # Final log
    write_log("\n\nBACKUP FINISHED")
    
    # Execution time
    end = time.time()
    elapsed = end - start
    write_log(f"\nBackup Script completed in {math.floor(elapsed / 60)} min {int(elapsed % 60)} sec")
    
    ############# Backup Check Script #############
    start = time.time()
    
    # Get current and previous month paths
    today = dt.datetime.today()
    first_day = today.replace(day=1)
    prev_month_date = first_day - dt.timedelta(days=1)
    
    prev_month = prev_month_date.strftime("%B")
    prev_year = prev_month_date.strftime("%Y")
    prev_backup_path = os.path.join(root_dir, f"{prev_month}_{prev_year}")
    
    curr_month = today.strftime("%B")
    curr_year = today.strftime("%Y")
    curr_backup_path = os.path.join(root_dir, f"{curr_month}_{curr_year}")
    
    # Read backups
    print("Reading previous backup data...")
    prev_features = read_backup_folder(prev_backup_path) if os.path.exists(prev_backup_path) else {}
    
    print("Reading current backup data...")
    curr_features = read_backup_folder(curr_backup_path) if os.path.exists(curr_backup_path) else {}
    
    # Compare backups
    missing_in_new = []
    new_in_current = []
    count_errors = {}
    
    for name, old_info in prev_features.items():
        if name in curr_features:
            old_count = old_info['count']
            new_count = curr_features[name]['count']
            if new_count < old_count:
                count_errors[name] = (old_count, new_count)
        else:
            missing_in_new.append(name)
    
    for name in curr_features:
        if name not in prev_features:
            new_in_current.append(name)
    
    # Generate report
    report_path = os.path.join(root_dir, f'Backups/Text_Logs/backup_report{version}_{start_time}.txt')
    print(f"Backup report: {report_path}")
    
    with open(report_path, "w") as report_file:
        def log(message):
            print(message)
            report_file.write(message + "\n")
    
        log("\n\n######################## BACKUP REPORT ########################")
    
        log(f"\n--- Missing in new backup ({len(missing_in_new)} items) ---")
        for name in missing_in_new:
            log(f"Missing dataset: {name} -> {prev_features[name]['path']}")
    
        log(f"\n--- New datasets in current backup ({len(new_in_current)} items) ---")
        for name in new_in_current:
            log(f"New dataset: {name} -> {curr_features[name]['path']}")
    
        log(f"\n--- Feature count decreases ({len(count_errors)} items) ---")
        for name, (old, new) in count_errors.items():
            log(f"{name} had {old} records before, now has {new}.")
    
        # Folder size check
        if os.path.exists(prev_backup_path) and os.path.exists(curr_backup_path):
            prev_size = folder_size(prev_backup_path)
            curr_size = folder_size(curr_backup_path)
            size_diff = curr_size[1] - prev_size[1]
            pct_change = (size_diff / prev_size[1]) * 100 if prev_size[1] > 0 else 0
    
            log(f"\n--- Backup folder size change ---")
            log(f"Previous: {round(prev_size[0], 2)} GB")
            log(f"Current : {round(curr_size[0], 2)} GB")
            log(f"Change  : {round(size_diff, 2)} MB ({round(pct_change, 1)}%)")
    
        # Execution time
        end = time.time()
        elapsed = end - start
        log(f"\nBackup Check Script completed in {math.floor(elapsed / 60)} min {int(elapsed % 60)} sec")

if __name__ == "__main__":
    main()