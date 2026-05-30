import mysql.connector
from Config import database_config  # فرض بر این است که تنظیمات در Config.py است

def get_connection():
    """ایجاد اتصال به دیتابیس بر اساس تنظیمات Config"""
    return mysql.connector.connect(**database_config)

def get_user_by_telegram_id(telegram_id):
    """جستجوی کاربر بر اساس شناسه تلگرام برای دریافت ID داخلی دیتابیس"""
    conn=get_connection()
    cursor=conn.cursor(dictionary=True)
    try:
        query = "SELECT * FROM users WHERE telegram_id = %s"
        cursor.execute(query, (telegram_id,))
        user = cursor.fetchone()
        return user
    except mysql.connector.Error as err:
        print(f"Error DQL (get_user_by_telegram_id): {err}")
        return None
    finally:
        cursor.close()
        conn.close()

def get_queries_by_user(user_id):
    """دریافت لیست تمام جستجوهای انجام شده توسط یک کاربر خاص"""
    conn=get_connection()
    cursor=conn.cursor(dictionary=True)
    try:
        query="SELECT * FROM spatial_queries WHERE user_id = %s ORDER BY register_date DESC"
        cursor.execute(query, (user_id,))
        results=cursor.fetchall()
        return results
    except mysql.connector.Error as err:
        print(f"Error DQL (get_queries_by_user): {err}")
        return []
    finally:
        cursor.close()
        conn.close()

def get_firms_by_query(query_id):
    """دریافت نقاط آتش‌سوزی ثبت شده برای یک Query مشخص"""
    conn=get_connection()
    cursor=conn.cursor(dictionary=True)
    try:
        query="SELECT * FROM firms_events WHERE query_id = %s"
        cursor.execute(query,(query_id,))
        results=cursor.fetchall()
        return results
    except mysql.connector.Error as err:
        print(f"Error DQL (get_firms_by_query): {err}")
        return []
    finally:
        cursor.close()
        conn.close()

def get_weather_by_query(query_id):
    """دریافت داده‌های هواشناسی ثبت شده برای یک Query مشخص"""
    conn=get_connection()
    cursor=conn.cursor(dictionary=True)
    try:
        query="SELECT * FROM weather_hourly WHERE query_id = %s ORDER BY timestamp ASC"
        cursor.execute(query, (query_id,))
        results=cursor.fetchall()
        return results
    except mysql.connector.Error as err:
        print(f"Error DQL (get_weather_by_query): {err}")
        return []
    finally:
        cursor.close()
        conn.close()

# این تابع برای چک کردن سریع وضعیت کلی دیتابیس مفید است (اختیاری)
def get_query_details(query_id):
    """دریافت جزئیات کامل یک کوئری به همراه اطلاعات مکانی"""
    conn=get_connection()
    cursor=conn.cursor(dictionary=True)
    try:
        query="SELECT * FROM spatial_queries WHERE id = %s"
        cursor.execute(query, (query_id,))
        return cursor.fetchone()
    except mysql.connector.Error as err:
        print(f"Error DQL (get_query_details): {err}")
        return None
    finally:
        cursor.close()
        conn.close()
