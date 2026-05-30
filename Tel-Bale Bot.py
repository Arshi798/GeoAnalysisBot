import telebot
import telebot.apihelper
import logging
import time
import datetime
import requests
import csv
import os
import math
import tempfile
import pandas as pd
import shapefile
import shutil #برای ساختن فایل زیپ برای فایل های gis
from datetime import datetime
from io import StringIO
from Config import *
import mysql.connector
from DML import insert_user,insert_spatial_query,insert_firms_event,insert_weather_hourly
from DQL import get_user_by_telegram_id,get_queries_by_user,get_firms_by_query,get_weather_by_query
from telebot.types import ReplyKeyboardMarkup,KeyboardButton,ReplyKeyboardRemove,InlineKeyboardMarkup,InlineKeyboardButton
logging.basicConfig(level=20,filename='project.log',format="%(asctime)s - %(levelname)s - %(message)s")

#-------------------------------------------------------APIs--------------------------------------------------
telebot.apihelper.API_URL="https://tapi.bale.ai/bot{0}/{1}"
bot=telebot.TeleBot(API_TOKEN)
user_steps=dict()   #{cid: steps}
user_data=dict()    #{cid : {lat,lon}}
user_history=dict() #برای چک کردن تاریخچه وضعیت ها

#-------------------------------------------------------توابع-------------------------------------------------
def get_weather_forecast(lat,lon,days=7):  #گرفتن دیتای اینده آب و هوا
    url="https://api.open-meteo.com/v1/forecast"
    params={
        "latitude":lat,
        "longitude":lon,
        "daily":"temperature_2m_max,wind_speed_10m_max,relative_humidity_2m_mean",
        "timezone":"auto",
        "forecast_days":days
    }
    response=requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    return response.json()

def get_weather_history(lat,lon,start_date,end_date):   #گرفتن دیتای گذشته آب و هوا
    url="https://archive-api.open-meteo.com/v1/era5"
    params={
        "latitude":lat,
        "longitude":lon,
        "start_date":start_date,
        "end_date":end_date,
        "daily":"temperature_2m_max,wind_speed_10m_max,relative_humidity_2m_mean",
        "timezone":"auto"
    }
    response=requests.get(url,params=params,timeout=15)
    response.raise_for_status()
    return response.json()

def get_firms_data(days):
    url=f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/VIIRS_NOAA20_NRT/world/{days}"
    response=requests.get(url)
    
    if response.status_code!=200:
        return None
    
    reader=csv.DictReader(StringIO(response.text))
    fires=[]

    for row in reader:
        fires.append({
            "lat": float(row["latitude"]),
            "lon": float(row["longitude"]),
            "brightness": row["bright_ti4"],
            "confidence": row["confidence"],
            "date": row["acq_date"],
            "time": row["acq_time"]
        })
    return fires

def reset_user(cid):
    prev_state = user_steps.get(cid)
    prev_data = user_data.get(cid)
    logging.info(f"UserReset | user={cid} | previous_state={prev_state} | had_data={prev_data is not None}")
    if cid in user_steps:
        user_steps.pop(cid)
    if cid in user_data:
        user_data.pop(cid)
    user_history.pop(cid,None)    

def set_state(cid,new_state):
    prev=user_steps.get(cid)
    logging.info(f'StateChange | user={cid} | from={prev} | to={new_state}')
    if prev is not None and prev != "":   
        user_history.setdefault(cid,[]).append(prev)
    user_steps[cid]=new_state     

def send_message(*args,**kwargs):
    try:
        return bot.send_message(*args,**kwargs)
    except Exception:
        logging.exception('send message faild.')

def menu_asli():
    markup=InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton('آب و هوا',callback_data='menu_weather'))
    markup.add(InlineKeyboardButton('رخداد آتش',callback_data='menu_fire'))
    markup.add(InlineKeyboardButton('راهنما',callback_data='menu_help'))
    return markup

def back_to_main_keyboard():  #این تابع برای بازگشت به صفحه اول و منوی اصلی نوشتم
    markup = ReplyKeyboardMarkup(resize_keyboard=True)
    markup.add(KeyboardButton('بازگشت به منوی اصلی'))
    return markup

def export_keyboard(): #این تابع رو برای خروجی گرفتن به صورت شیپ فایل یا اکسل نوشتم
    kb=InlineKeyboardMarkup()
    kb.add(InlineKeyboardButton("📥 دانلود Excel", callback_data="export_excel"))
    kb.add(InlineKeyboardButton("🗺 دانلود Shapefile", callback_data="export_shp"))
    kb.add(InlineKeyboardButton("🔙 بازگشت", callback_data="back"))
    return kb

def go_back(cid):    #این تابع رو برای بازگشت مرحله ای نوشتم
    history=user_history.get(cid)
    if history and len(history)>0:
        previous_state=history.pop()
        user_steps[cid]=previous_state
        return previous_state
    else:
        user_steps.pop(cid,None)
        user_history.pop(cid,None)
        return None
    
def gen_back_markup():
    markup=InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton('بازگشت', callback_data='back'))
    return markup  

def future_days_keyboard():
    markup=InlineKeyboardMarkup()
    for i in range(1,8):
        markup.add(InlineKeyboardButton(f'{i}روز آینده',callback_data=f'future_day_{i}'))
    markup.add(InlineKeyboardButton(' بازگشت', callback_data='back'))  
    return markup
def weather_variable_keyboard():
    markup=InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton('دما', callback_data='weather_temp'))
    markup.add(InlineKeyboardButton('باد', callback_data='weather_wind'))
    markup.add(InlineKeyboardButton('رطوبت', callback_data='weather_humidity'))
    markup.add(InlineKeyboardButton('بازگشت', callback_data='back'))
    return markup

def fire_radius_keyboard():
    markup=InlineKeyboardMarkup()
    for i in [10,25,50,100,200]:
        markup.add(InlineKeyboardButton(f'{i} کیلومتر',callback_data=f'fire_radius_{i}'))
    markup.add(InlineKeyboardButton('بازگشت',callback_data='back'))   
    return markup

def fire_days_keyboard():
    markup=InlineKeyboardMarkup()
    for j in [1,2,3,4,5,6,7]:
        markup.add(InlineKeyboardButton(f"{j} روز گذشته", callback_data=f"fire_days_{j}"))
    markup.add(InlineKeyboardButton('بازگشت',callback_data='back'))
    return markup    

def haversine(lat1, lon1, lat2, lon2):  #این بخش برای محاسبه شعاع در بخش رخداد آتش نوشته شده
    R=6371  # Earth radius in kilometers

    phi1=math.radians(lat1)
    phi2=math.radians(lat2)
    delta_phi=math.radians(lat2-lat1)
    delta_lambda=math.radians(lon2-lon1)

    a=(math.sin(delta_phi / 2) ** 2 +math.cos(phi1) * math.cos(phi2) *math.sin(delta_lambda / 2) ** 2)
    c=2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return R * c  # distance in km
def filter_by_radius(center_lat,center_lon,radius_km,fire_data):
    filtered=[]
    for record in fire_data:
        # Normalize keys
        lat=record.get("latitude") or record.get("lat") or record.get("Latitude") or record.get("LAT")
        lon=record.get("longitude") or record.get("lon") or record.get("Longitude") or record.get("LON")
        if lat is None or lon is None:
            continue
        distance=haversine(center_lat, center_lon, lat, lon)
        if distance<=radius_km:
            record["distance_km"]=round(distance,2)
            filtered.append(record)
    return filtered

def export_to_excel(filtered_data,filename):  #این تابع برای گرفتن خروجی به صورت فایل اکسل نوشته شده
    df=pd.DataFrame(filtered_data)
    path= f"/tmp/{filename}.xlsx"
    df.to_excel(path,index=False)
    return path

def export_to_shapefile(filtered_data,filename):
    # اگر داده خالی بود، فایل خالی ولی معتبر برمی‌گردانیم
    if not filtered_data:
        empty_zip=f"/tmp/{filename}_empty.zip"
        with tempfile.TemporaryDirectory() as tmpdir:
            shutil.make_archive(tmpdir, "zip", tmpdir)
            shutil.move(f"{tmpdir}.zip", empty_zip)
        return empty_zip

    # ساخت یک پوشه موقت برای Shapefile
    folder=f"/tmp/{filename}"
    os.makedirs(folder,exist_ok=True)
    shp_path=f"{folder}/{filename}"
    # ساخت Writer
    w=shapefile.Writer(shp_path, shapefile.POINT)
    # تعریف فیلدها (حداکثر 10 کاراکتر)
    w.field("DATE", "C")
    w.field("TIME", "C")
    w.field("BRIGHT", "F", decimal=2)
    w.field("CONF", "F", decimal=2)
    # نوشتن داده‌ها
    for d in filtered_data:
        lat=float(d["lat"])
        lon=float(d["lon"])
        # تبدیل امن confidence
        raw_conf=str(d.get("confidence","")).strip().lower()
        conf_map={
            "l":33,
            "low":33,
            "n":66,
            "nominal":66,
            "h":100,
            "high":100
        }
        if raw_conf in conf_map:
            conf=conf_map[raw_conf]
        else:
            try:
                conf=float(raw_conf)
            except:
                conf=0
        w.point(lon, lat)
        w.record(
            str(d.get("date", "")),
            str(d.get("time", "")),
            float(d.get("brightness") or 0),
            conf)
    w.close()
    # اضافه کردن فایل .prj (سیستم مختصات WGS84)
    with open(f"{shp_path}.prj", "w") as f:
        f.write('GEOGCS["WGS 84",DATUM["WGS_1984",''SPHEROID["WGS 84",6378137,298.257223563]],''PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]]')
    # ساخت ZIP نهایی
    zip_path=shutil.make_archive(f"/tmp/{filename}", "zip", folder)
    return zip_path

def export_weather_to_excel(data,cid):
    daily=data.get("daily",{})

    times=daily.get("time",[])
    tmax=daily.get("temperature_2m_max",[])
    tmin=daily.get("temperature_2m_min",[])
    rows=[]
    for i in range(len(times)):
        rows.append({
            "date":times[i],
            "temp_max":tmax[i] if i<len(tmax) else None,
            "temp_min":tmin[i] if i<len(tmin) else None})

    df=pd.DataFrame(rows)
    # ذخیره در همان پوشه‌ی bale.py
    base_dir=os.path.dirname(os.path.abspath(__file__))
    file_path=os.path.join(base_dir,f"weather_{cid}.xlsx")

    df.to_excel(file_path,index=False)
    return file_path

def export_weather_to_shp(data,cid):
    # ۱. تبدیل اجباری مختصات به عدد اعشاری (حل خطای تصویر شما)
    try:
        lat=float(data.get("lat",0))
        lon=float(data.get("lon",0))
    except (ValueError, TypeError):
        lat,lon=0.0, 0.0
    # ۲. استخراج لیست‌های موازی از Open-Meteo
    daily=data.get("daily",{})
    times=daily.get("time",[])
    tmax=daily.get("temperature_2m_max",[])
    humid=daily.get("relative_humidity_2m_max",[])
    wind=daily.get("wind_speed_10m_max",[])

    # ۳. مدیریت مسیر موقت (سازگار با ویندوز و لینوکس)
    temp_root=tempfile.gettempdir()
    folder=os.path.join(temp_root,f"weather_shp_{cid}")
    os.makedirs(folder, exist_ok=True)
    shp_base=os.path.join(folder,"weather")
    # ۴. ایجاد فایل Shapefile
    w=shapefile.Writer(shp_base,shapefile.POINT)
    w.field("Date","C")
    w.field("Temp_Max","F",10,2)
    w.field("Humid","N")
    w.field("Wind_Spd","F",10,2)
    # ۵. پر کردن رکوردها (حلقه اصلاح شده)
    for i in range(len(times)):
        w.point(lon, lat) # حالا lon و lat قطعا float هستند
        w.record(
            str(times[i]),
            float(tmax[i]) if i<len(tmax) and tmax[i] is not None else 0.0,
            int(humid[i]) if i<len(humid) and humid[i] is not None else 0,
            float(wind[i]) if i<len(wind) and wind[i] is not None else 0.0)
    w.close()
    # ۶. ساخت فایل .prj برای شناسایی سیستم مختصات (WGS84)
    with open(f"{shp_base}.prj","w") as f:
        f.write('GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["Degree",0.0174532925199433]]')
    # ۷. فشرده‌سازی و پاکسازی
    zip_output=os.path.join(temp_root,f"weather_{cid}")
    zip_path=shutil.make_archive(zip_output,"zip",folder)
    shutil.rmtree(folder)
    return zip_path

def export_fire_to_excel(data,cid):
    df=pd.DataFrame(data)
    base_dir=os.path.dirname(os.path.abspath(__file__))
    file_path=os.path.join(base_dir,f"fire_{cid}.xlsx")
    df.to_excel(file_path, index=False)
    return file_path

def export_fire_to_shp(fires, cid):
    return export_to_shapefile(fires, f"fires_{cid}")
#-------------------------------------------------------هندلر ها---------------------------------------------------
@bot.message_handler(commands=['start'])
def start_handler(message):
    cid=message.chat.id
    telegram_id=message.from_user.id
    username=message.from_user.username
    name=message.from_user.first_name
    insert_user(telegram_id, username, name)
    send_message(cid,'به ربات خوش آمدید\nلطفا گزینه مورد نظر را انتخاب کنید',reply_markup=menu_asli())
    logging.info(f'UserCommand | user={cid} | command=/start')

@bot.message_handler(func=lambda message: message.text=='بازگشت به منوی اصلی')
def back_to_main_menu(message):
    cid=message.chat.id
    logging.info(f'UserAction | user={cid} | action=back_to_main_menu')
    reset_user(cid)
    send_message(cid,'به منوی اصلی بازگشتید.',reply_markup=ReplyKeyboardRemove())
    send_message(cid,'لطفا گزینه مورد نظر را انتخاب کنید',reply_markup=menu_asli())

@bot.callback_query_handler(func=lambda call:True)
def callback_handler(call):
    bot.answer_callback_query(call.id)
    cid=call.message.chat.id
    mid=call.message.message_id
    logging.info(f'UserCallback | user={cid} | data={call.data} | message_id={mid}')
    data=call.data
    if data=='back':
        prev_state=go_back(cid)
        if prev_state is None:
            reset_user(cid)
            send_message(cid,'بازگشت به منوی اصلی',reply_markup=menu_asli())
            return
        
        elif prev_state=='weather_location':
            markup=ReplyKeyboardMarkup(resize_keyboard=True)
            markup.add(KeyboardButton("ارسال لوکیشن 📍",request_location=True))
            markup.add(KeyboardButton("بازگشت به منوی اصلی"))
            send_message(cid,"لطفاً موقعیت را ارسال کنید:",reply_markup=markup)
            return

        elif prev_state=='weather_time_range':
            markup=InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton('آینده',callback_data='weather_future'))
            markup.add(InlineKeyboardButton('گذشته',callback_data='weather_past'))
            markup.add(InlineKeyboardButton('بازگشت',callback_data='back'))
            send_message(cid,'میخواهی آب و هوا برای آینده باشد یا گذشته؟',reply_markup=markup)
            return
        elif prev_state=='weather_future_days':
            send_message(cid,'برای چند روز آینده می‌خواهید؟',reply_markup=future_days_keyboard())
            return
        elif prev_state=='weather_variable':
            send_message(cid,'کدام متغیر آب و هوا را میخواهی؟',reply_markup=weather_variable_keyboard())
            return
        elif prev_state=='fire_location':
            markup=ReplyKeyboardMarkup(resize_keyboard=True)
            markup.add(KeyboardButton("ارسال لوکیشن 📍",request_location=True))
            markup.add(KeyboardButton("بازگشت به منوی اصلی"))
            send_message(cid,"لطفاً موقعیت را ارسال کنید:",reply_markup=markup)
            return
        elif prev_state=='fire_radius':
            send_message(cid," لطفاً شعاع جستجو را انتخاب کنید:",reply_markup=fire_radius_keyboard())
            return
        elif prev_state=='fire_days':
            send_message(cid,"لطفاً بازه زمانی را انتخاب کنید:",reply_markup=fire_days_keyboard())
            return

    try:    #برای جلوگیری از تکرار پاک کردن و typing،اونو بالا قرار دادم به جای تکرار توی هر بخش
        bot.delete_message(cid,mid)
    except Exception:
        logging.exception('delet_message failed.')    
    bot.send_chat_action(cid, "typing")
    time.sleep(1)    

    if data=='menu_weather':
        set_state(cid,'weather_location')
        user_data[cid]={}
        markup=ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add(KeyboardButton("ارسال لوکیشن 📍",request_location=True))
        markup.add(KeyboardButton("بازگشت به منوی اصلی"))
        send_message(cid,"✅ بخش آب و هوا فعال شد\n\n""لطفاً یکی از روش‌های زیر را انتخاب کنید:\n""1️⃣ ارسال لوکیشن\n"
            "2️⃣ وارد کردن دستی مختصات\n\n""فرمت دستی:\nlat,lon\nمثال:\n35.6892,51.3890",reply_markup=markup)
        return

    elif data=='menu_fire':
        set_state(cid,'fire_location')
        user_data[cid]={}

        markup=ReplyKeyboardMarkup(resize_keyboard=True)
        markup.add(KeyboardButton("ارسال لوکیشن 📍",request_location=True))
        markup.add(KeyboardButton("بازگشت به منوی اصلی"))
        send_message(cid,"✅ بخش رخداد آتش فعال شد\n\n""لطفاً یکی از روش‌های زیر را انتخاب کنید:\n""1️⃣ ارسال لوکیشن\n"
        "2️⃣ وارد کردن دستی مختصات\n\n""فرمت دستی:\n""lat,lon\n""مثال:\n""35.6892,51.3890",reply_markup=markup)
    elif data=='menu_help':
        send_message(cid,'✅بخش راهنما انتخاب شد')   
    elif data=='weather_future':
        user_data[cid]['time_range']='future'
        set_state(cid,'weather_future_days')
        send_message(cid,' برای چند روز آینده می‌خواهید؟',reply_markup=future_days_keyboard())   
        return
    elif data=='weather_past':
        user_data[cid]['time_range']='past'
        set_state(cid,'weather_past_range')
        send_message(cid,"بازه زمانی گذشته را وارد کنید.\n""فرمت:\n""YYYY-MM-DD,YYYY-MM-DD\n\n""مثال:\n""2024-01-05,2024-01-10")    
        return 
    elif data.startswith('future_day_'):
        days=int(data.split('_')[-1])
        user_data[cid]['future_days']=days
        set_state(cid,'weather_variable')
        send_message(cid,f'✔ تعداد {days} روز آینده ثبت شد.\nحالا متغیر مورد نظر را انتخاب کنید:',
        reply_markup=weather_variable_keyboard())

    elif data in ['weather_temp','weather_wind','weather_humidity']:
        if user_steps.get(cid)!='weather_variable':
            send_message(cid,'ابتدا موقعیت را ارسال کنید!')
            return
            
        lat=user_data[cid].get('lat')
        lon=user_data[cid].get('lon')
        if lat is None or lon is None:
            send_message(cid,"ابتدا موقعیت را ارسال کنید.")
            return
        time_range=user_data[cid].get('time_range')  
        
        if data=='weather_temp':
            api_field='temperature_2m_max'
            unit='°C'
            name='دما'
        elif data=='weather_wind':
            api_field='wind_speed_10m_max'
            unit='km/h'
            name='باد'
        elif data=='weather_humidity':
            api_field='relative_humidity_2m_mean'
            unit='%'
            name='رطوبت'

        result_text=f'📍 موقعیت:\n{lat},{lon}\n'
        try:
            if time_range=='future':
                days=user_data[cid].get('future_days', 7)
                result_text +=f'\n⏳ بازه زمانی: {days} روز آینده\n'
                data_api=get_weather_forecast(lat,lon,days)

            else:
                start=user_data[cid]['start_date']
                end=user_data[cid]['end_date']
                result_text +=f'\n⏳ بازه زمانی: {start} تا {end}\n'
                data_api=get_weather_history(lat,lon,start,end)

            daily=data_api.get('daily',{})
            dates=daily.get('time',[])
            values=daily.get(api_field,[])

            for i in range(len(dates)):
                result_text +=f'\n📆 {dates[i]}\n{name}: {values[i]} {unit}\n'
            send_message(cid, result_text, reply_markup=back_to_main_keyboard())

            user_data.setdefault(cid,{}) #ذخیره داده API برای خروجی گرفتن
            user_data[cid]['export_raw']=data_api
            user_data[cid]['export_type']='weather'
            user_steps[cid] ='export_options'
            send_message(cid,'در صورت نیاز نوع خروجی فایل را انتخاب کنید:',reply_markup=export_keyboard())

        except Exception as e:
            print(f"Error: {e}")
            send_message(cid, "❌ خطا در دریافت اطلاعات از هواشناسی. لطفاً دوباره تلاش کنید.")
        
    elif data.startswith('fire_radius_'):
        cid=call.message.chat.id
        radius=int(data.split('_')[-1])
        user_data[cid]['radius']=radius
        
        set_state(cid,'fire_days')
        send_message(cid,f"شعاع {radius} کیلومتر ثبت شد.\n\n""لطفاً بازه زمانی را انتخاب کنید:",reply_markup=fire_days_keyboard())

    elif data.startswith('fire_days_'):
        days=int(data.split('_')[-1])
        user_data[cid]['days'] = days

        lat=user_data[cid].get('lat')
        lon=user_data[cid].get('lon')
        if lat is None or lon is None:
            send_message(cid, "ابتدا موقعیت را ارسال کنید.")
            return
        radius=user_data[cid]['radius']
        send_message(cid," در حال دریافت داده های آتش.....\n""دریافت اطلاعات ممکن است کمی زمانبر باشد")
        try:
            fires=get_firms_data(days)
            center_lat=lat
            center_lon=lon
            filtered_data=filter_by_radius(center_lat,center_lon,radius,fires)
            if not filtered_data:
                send_message(cid,f"هیچ رخدادی در شعاع {radius} کیلومتر یافت نشد.",reply_markup=back_to_main_keyboard())
                reset_user(cid)
                return

            user=get_user_by_telegram_id(call.from_user.id)
            if not user:
                send_message(cid, "کاربر در دیتابیس ثبت نشده.")
                return
            user_id=int(user["id"])

            now = datetime.datetime.utcnow()
            start_date = (now - datetime.timedelta(days=days)).strftime('%Y-%m-%d')
            end_date = now.strftime('%Y-%m-%d')

            # برای API هواشناسی
            start_str = start_date
            end_str = end_date

            query_id = insert_spatial_query(
                user_id=user_id,
                query_type="CIRCLE",
                start_date=start_date,
                end_date=end_date,
                center_lat=center_lat,
                center_lon=center_lon,
                radius_km=radius)

            try:
                weather=get_weather_history(center_lat,center_lon,start_str,end_str)
                if weather and "daily" in weather:
                    daily=weather["daily"]
                    times=daily.get("time",[])
                    temps=daily.get("temperature_2m_max",[])
                    humidity=daily.get("relative_humidity_2m_mean",[])
                    winds=daily.get("wind_speed_10m_max",[])
                    for i in range(len(times)):
                        insert_weather_hourly(
                            query_id=query_id,
                            timestamp=times[i],
                            temperature=temps[i] if i < len(temps) else None,
                            humidity=humidity[i] if i < len(humidity) else None,
                            windspeed=winds[i] if i < len(winds) else None)
            except Exception as weather_error:
                print(f"[WEATHER ERROR] {weather_error}")

            for fire in filtered_data:
                insert_firms_event(
                    query_id=query_id,
                    latitude=fire.get("lat") or fire.get("latitude"),
                    longitude=fire.get("lon") or fire.get("longitude"),
                    brightness=fire.get("brightness"),
                    confidence=fire.get("confidence"),
                    satellite=fire.get("satellite", "UNKNOWN"),
                    acq_date=fire.get("date"),
                    acq_time=fire.get("time"))

            msg=f" نتیجه جستجو ({days} روز گذشته)\n"
            msg+=f" موقعیت: {lat},{lon}\n"
            msg+=f" شعاع: {radius} کیلومتر\n\n"
            msg+=f" تعداد رخدادها: {len(filtered_data)}\n\n"
            msg+="نمونه آتش‌ها:\n\n"

            for f in filtered_data[:5]:
                msg+=f" {f['date']} {f['time']}\n"
                msg+=f"Lat: {f['lat']} | Lon: {f['lon']}\n"
                msg+=f"Brightness: {f['brightness']}\n"
                msg+=f"Confidence: {f['confidence']}\n\n"
            send_message(cid, msg)
            user_data.setdefault(cid, {})

            user_data[cid]['export_raw']=filtered_data
            user_data[cid]['export_type']='fire'
            user_steps[cid]='export_options'
            send_message(cid,'در صورت نیاز نوع خروجی فایل را انتخاب کنید:',reply_markup=export_keyboard())
        except Exception as e:
            print(f"[FIRE SEARCH ERROR] {e}")
            send_message(cid,"خطا در پردازش داده‌ها. لطفاً مجدداً تلاش کنید.")

    elif data=="export_excel":
        cid=call.message.chat.id
        send_message(cid,"در حال ساخت فایل Excel، لطفاً صبر کنید...")
        export_type=user_data.get(cid,{}).get("export_type")
        export_raw=user_data.get(cid,{}).get("export_raw")
        if not export_type or not export_raw:
            send_message(cid, "❌ داده‌ای برای خروجی گرفتن پیدا نشد.")
            return
        if export_type=="weather":
            file_path=export_weather_to_excel(export_raw,cid)
        elif export_type=="fire":
            file_path=export_fire_to_excel(export_raw,cid)
        else:
            send_message(cid,"❌ نوع داده ناشناخته است.")
            return

        try:
            with open(file_path,'rb') as f:
                bot.send_document(cid, f)
        except Exception as e:
            send_message(cid, f"❌ خطا در ارسال فایل: {e}")
        finally:
            try:
                os.remove(file_path)
            except:
                pass

        return

    elif data=="export_shp":
        cid=call.message.chat.id
        send_message(cid, "در حال ساخت فایل Shapefile، لطفاً صبر کنید...")
        export_type=user_data.get(cid,{}).get("export_type")
        export_raw=user_data.get(cid,{}).get("export_raw")
        if not export_type or not export_raw:
            send_message(cid, "❌ داده‌ای برای خروجی گرفتن پیدا نشد.")
            return
        if export_type=="weather":
            file_path=export_weather_to_shp(export_raw,cid)
        elif export_type=="fire":
            file_path=export_fire_to_shp(export_raw,cid)
        else:
            send_message(cid, "❌ نوع داده ناشناخته است.")
            return

        try:
            with open(file_path,'rb') as f:
                bot.send_document(cid,f)
        except Exception as e:
            send_message(cid, f"❌ خطا در ارسال فایل: {e}")
        finally:
            try:
                os.remove(file_path)
            except:
                pass
        return

    elif data=='back_main':
        reset_user(cid)
        send_message(cid,'بازگشت به منو اصلی',reply_markup=menu_asli())    


@bot.message_handler(func=lambda message: user_steps.get(message.chat.id)=='weather_past_range')
def weather_past_range_handler(message):
    cid=message.chat.id
    text=message.text.strip()
    logging.info(f'UserInput | user={cid}  | text={text}')
    if ',' not in text:
        send_message(cid," لطفاً دو تاریخ را با کاما جدا کنید.\nمثل:\n2024-01-05,2024-01-10")
        return

    parts=text.split(',')
    if len(parts)!=2:
        send_message(cid," فرمت نادرست است. فقط یک کاما باید باشد.\nمثل:\n2024-01-05,2024-01-10")
        return
    
    start_str=parts[0].strip()
    end_str=parts[1].strip()
    try:
        start_date=datetime.strptime(start_str,"%Y-%m-%d")
        end_date=datetime.strptime(end_str,"%Y-%m-%d")
    except:
        send_message(cid," تاریخ معتبر نیست.\nفرمت درست:\nYYYY-MM-DD,YYYY-MM-DD")
        return

    if start_date>end_date:
        send_message(cid," تاریخ شروع باید قبل از تاریخ پایان باشد.")
        return
    user_data.setdefault(cid,{})
    user_data[cid]['start_date']=start_str
    user_data[cid]['end_date']= end_str
    set_state(cid,'weather_variable')
    send_message(cid,"✅ بازه زمانی معتبر است.\n\nحالا متغیر مورد نظر را انتخاب کنید:",reply_markup=weather_variable_keyboard())

@bot.message_handler(content_types=['location'])
def handle_location_gps(message):
    cid=message.chat.id
    lat=message.location.latitude
    lon=message.location.longitude
    logging.info(f'UserInput | user={cid} | type=location | lat={message.location.latitude} | lon={message.location.longitude}')

    user_data.setdefault(cid,{})
    user_data[cid]['lat']=lat
    user_data[cid]['lon']=lon

    if user_steps.get(cid)=='weather_location':
        send_message(cid,f"✅ موقعیت دریافت شد\n\nLatitude: {lat}\nLongitude: {lon}",reply_markup=ReplyKeyboardRemove())
        set_state(cid,'weather_time_range')

        markup=InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("آینده",callback_data="weather_future"))
        markup.add(InlineKeyboardButton("گذشته",callback_data="weather_past"))
        markup.add(InlineKeyboardButton("بازگشت",callback_data="back"))

        send_message(cid,"لطفاً بازه زمانی را انتخاب کنید:",reply_markup=markup)
        return

    if user_steps.get(cid)=='fire_location':
        send_message(cid,f"✅ موقعیت دریافت شد\n\nLatitude: {lat}\nLongitude: {lon}",reply_markup=ReplyKeyboardRemove())
        set_state(cid,'fire_radius')
        send_message(cid, "لطفاً شعاع جستجو را انتخاب کنید:", reply_markup=fire_radius_keyboard())
        return

@bot.message_handler(func=lambda message:user_steps.get(message.chat.id)=='weather_location')
def weather_location_manual(message):
    cid=message.chat.id
    try:
        lat,lon=map(float, message.text.split(","))
    except:
        send_message(cid,"❌ فرمت اشتباه است.\nمثال:\n35.6892,51.3890")
        return

    user_data.setdefault(cid,{})
    user_data[cid]['lat']=lat
    user_data[cid]['lon']=lon

    set_state(cid,'weather_time_range')

    markup=InlineKeyboardMarkup()
    markup.add(InlineKeyboardButton("آینده",callback_data="weather_future"))
    markup.add(InlineKeyboardButton("گذشته",callback_data="weather_past"))
    markup.add(InlineKeyboardButton("بازگشت",callback_data="back"))
    send_message(cid,"✅ مختصات دریافت شد\nلطفاً بازه زمانی را انتخاب کنید:",reply_markup=markup)
 

@bot.message_handler(func=lambda message:user_steps.get(message.chat.id)=='fire_location')
def fire_location_manual(message):
    cid=message.chat.id
    text=message.text.strip()

    try:
        lat_str,lon_str=text.split(',')
        lat=float(lat_str)
        lon=float(lon_str)

    except ValueError:
        send_message(cid," فرمت مختصات اشتباه است\n\n""فرمت صحیح:\n""lat,lon\n\n""مثال:\n""35.6892,51.3890")
        return

    user_data[cid]['lat']=lat
    user_data[cid]['lon']=lon
    send_message(cid,f"✅ موقعیت ثبت شد\n\n"f"Latitude: {lat}\n"f"Longitude: {lon}",reply_markup=ReplyKeyboardRemove())

    set_state(cid,'fire_radius')
    send_message(cid, " لطفاً شعاع جستجو را انتخاب کنید:", reply_markup=fire_radius_keyboard())


@bot.message_handler(func=lambda message: user_steps.get(message.chat.id) is None)
def echo_message(message):
    bot.reply_to(message, message.text)

bot.infinity_polling()