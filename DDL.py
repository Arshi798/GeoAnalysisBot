import mysql.connector
from Config import database_config, database_name


def drop_create_database():
    conn=mysql.connector.connect(**database_config)
    cursor=conn.cursor()
    cursor.execute(f"DROP DATABASE IF EXISTS {database_name}")
    cursor.execute(f"CREATE DATABASE {database_name}")
    conn.commit()
    cursor.close()
    conn.close()

def create_table_users():
    conn=mysql.connector.connect(database=database_name,**database_config)
    cursor=conn.cursor()
    cursor.execute("""
        CREATE TABLE users (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            telegram_id BIGINT NOT NULL UNIQUE,
            username VARCHAR(50),
            name VARCHAR(50) NOT NULL,
            register_date DATETIME DEFAULT CURRENT_TIMESTAMP);
    """)
    conn.commit()
    cursor.close()
    conn.close()

def create_table_spatial_queries():
    conn=mysql.connector.connect(database=database_name,**database_config)
    cursor=conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS spatial_queries (
            id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            user_id BIGINT UNSIGNED NOT NULL,
            query_type ENUM('POINT','BBOX','CIRCLE') NOT NULL,
            center_lat DOUBLE NULL,
            center_lon DOUBLE NULL,
            radius_km DOUBLE NULL,
            min_lat DOUBLE NULL,
            min_lon DOUBLE NULL,
            max_lat DOUBLE NULL,
            max_lon DOUBLE NULL,
            start_date DATE NULL,
            end_date DATE NULL,
            register_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
                ON DELETE CASCADE);
    """)
    conn.commit()
    cursor.close()
    conn.close()

def create_table_firms_events():
    conn=mysql.connector.connect(database=database_name,**database_config)
    cursor=conn.cursor()
    cursor.execute("""
        CREATE TABLE firms_events (
            id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            query_id INT UNSIGNED NOT NULL,
            latitude DOUBLE NOT NULL,
            longitude DOUBLE NOT NULL,
            brightness DOUBLE,
            confidence VARCHAR(10),
            satellite VARCHAR(10),
            acq_date DATE,
            acq_time INT,
            register_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (query_id) REFERENCES spatial_queries(id)
                ON DELETE CASCADE);
    """)
    conn.commit()
    cursor.close()
    conn.close()

def create_table_weather_hourly():
    conn=mysql.connector.connect(database=database_name,**database_config)
    cursor=conn.cursor()
    cursor.execute("""
        CREATE TABLE weather_hourly (
            id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            query_id INT UNSIGNED NOT NULL,
            timestamp DATETIME NOT NULL,
            temperature_2m DOUBLE,
            apparent_temperature DOUBLE,
            wind_speed_10m DOUBLE,
            relative_humidity_2m DOUBLE,
            register_date DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (query_id) REFERENCES spatial_queries(id)
                ON DELETE CASCADE);
    """)
    conn.commit()
    cursor.close()
    conn.close()

if __name__=="__main__":
    drop_create_database()
    create_table_users()
    create_table_spatial_queries()
    create_table_firms_events()
    create_table_weather_hourly()
    print("All done!")
