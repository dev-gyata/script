FROM python:3.11-slim

# Install GDAL and geospatial dependencies
RUN apt-get update && apt-get install -y \
    gdal-bin \
    libgdal-dev \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Set GDAL environment variables
ENV GDAL_CONFIG=/usr/bin/gdal-config
ENV CPLUS_INCLUDE_PATH=/usr/include/gdal
ENV C_INCLUDE_PATH=/usr/include/gdal

# Install Python packages
# RUN pip install --no-cache-dir \
#     geopandas==0.14.1 \
#     pandas==2.1.4 \
#     requests==2.31.0 \
#     openpyxl==3.1.2 \
#     shapely==2.0.2 \
#     fiona==1.9.5 \
#     pyproj==3.6.1

RUN pip install --no-cache-dir \
    geopandas==0.14.1 \
    pandas==2.1.4 \
    requests==2.31.0 \
    openpyxl==3.1.2 \
    shapely==2.1.2 \
    fiona==1.10.1 \
    pyproj==3.7.2 \
    celery \
    redis \
    python-dotenv

# Create necessary directories
RUN mkdir -p /data/ArcGIS_Online/Backups/Text_Logs \
    /data/ArcGIS_Online/Backups/Backup_Error_Log

WORKDIR /app

# Copy the script and app
COPY . /app/


# Mount point for data
VOLUME ["/data"]

# Set environment variables (will be overridden by docker-compose)
ENV AGOL_USERNAME="ChatsworthIT" \
    AGOL_PASSWORD="Mansa@12/07394846546" \
    AGOL_ORG_URL="https://www.arcgis.com"

# Run the script
CMD ["python", "backup_script_1.py" ]