import mysql.connector
from Config import *

print("DEBUG: DML LOADED FROM SERVER ✅")
def get_connection():
    conn_config=database_config.copy()
    conn_config["database"]=database_name
    print("DEBUG-CONFIG:", conn_config)
    return mysql.connector.connect(**conn_config)
# ------------------------------- کاربرا ---------------------------------
def insert_user(telegram_id,username=None,name=None):
    conn=get_connection()
    cursor=conn.cursor()

    query="""
        INSERT INTO users (telegram_id, username, name)
        VALUES (%s, %s, %s)
        ON DUPLICATE KEY UPDATE
            username=VALUES(username),
            name=VALUES(name)
    """

    cursor.execute(query,(telegram_id,username,name))
    conn.commit()
    cursor.close()
    conn.close()
# ---------------------------- کوئری های مکانی ---------------------------------
def insert_spatial_query(user_id,query_type,start_date,end_date, center_lat=None,center_lon=None, radius_km=None,
     min_lat=None,min_lon=None,max_lat=None,max_lon=None):
    conn=get_connection()
    cursor=conn.cursor()
    query="""
        INSERT INTO spatial_queries
        (user_id, query_type, start_date, end_date,
         center_lat, center_lon, radius_km,
         min_lat, min_lon, max_lat, max_lon)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    cursor.execute(query,(
        user_id,
        query_type,
        start_date,
        end_date,
        center_lat,
        center_lon,
        radius_km,
        min_lat,
        min_lon,
        max_lat,
        max_lon))

    conn.commit()
    row_id=cursor.lastrowid
    cursor.close()
    conn.close()
    return row_id
# --------------------------------- رخداد آتش ---------------------------------
def insert_firms_event(query_id,latitude,longitude, brightness,confidence, satellite,acq_date,acq_time):
    conn=get_connection()
    cursor=conn.cursor()
    query="""
        INSERT INTO firms_events
        (query_id, latitude, longitude, brightness,
         confidence, satellite, acq_date, acq_time)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """
    cursor.execute(query,(
        query_id,
        latitude,
        longitude,
        brightness,
        confidence,
        satellite,
        acq_date,
        acq_time))
    conn.commit()
    cursor.close()
    conn.close()
# --------------------------------- آب و هوا ---------------------------------
def insert_weather_hourly(query_id,timestamp,temperature_2m,apparent_temperature,wind_speed_10m,relative_humidity_2m):
    conn=get_connection()
    cursor=conn.cursor()
    query="""
        INSERT INTO weather_hourly
        (query_id, timestamp, temperature_2m,
         apparent_temperature, wind_speed_10m,
         relative_humidity_2m)
        VALUES (%s, %s, %s, %s, %s, %s)
    """
    cursor.execute(query,(
        query_id,
        timestamp,
        temperature_2m,
        apparent_temperature,
        wind_speed_10m,
        relative_humidity_2m))
    conn.commit()
    cursor.close()
    conn.close()
