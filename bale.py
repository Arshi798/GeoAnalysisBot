import telebot
import telebot.apihelper
import logging
import time
import requests
import csv
from datetime import datetime
from io import StringIO
from telebot.types import ReplyKeyboardMarkup,KeyboardButton,ReplyKeyboardRemove,InlineKeyboardMarkup,InlineKeyboardButton
#-------------------------------------------------------APIs--------------------------------------------------
MAP_KEY = "76553951c643d8387a4e976e4b528dd2"
telebot.apihelper.API_URL = "https://tapi.bale.ai/bot{0}/{1}"

API_TOKEN ="1257045462:ZT6xv-goTAemUkLD9Ail88A49aZBN8rtVBA"

bot=telebot.TeleBot(API_TOKEN)
user_steps=dict()   #{cid: steps}
user_data=dict()    #{cid : {lat,lon}}
user_history=dict()
def listener(messages):
    for m in messages:

        cid = m.chat.id
        name = m.from_user.first_name or m.from_user.username

        # TEXT
        if m.content_type == 'text':
            print(f"[TEXT] {name} ({cid}): {m.text}")

        # LOCATION
        elif m.content_type == 'location':
            print(f"[GPS] {name} ({cid}): lat={m.location.latitude}, lon={m.location.longitude}")

        # BUTTONS (callback)
        elif m.content_type == 'json':
            if 'data' in m.json and 'callback_query' in m.json:
                data = m.json['callback_query']['data']
                print(f"[BTN] {name} ({cid}): {data}")

        # ANY OTHER CONTENT
        else:
            print(f"[{m.content_type.upper()}] {name} ({cid}) sent something")
            

# activate listener
bot.set_update_listener(listener)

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
    if cid in user_steps:
        user_steps.pop(cid)
    if cid in user_data:
        user_data.pop(cid)
    user_history.pop(cid,None)    

def set_state(cid,new_state):
    prev=user_steps.get(cid)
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
#-------------------------------------------------------هندلر ها---------------------------------------------------
@bot.message_handler(commands=['start'])
def start_handler(message):
    cid=message.chat.id
    send_message(cid,'به ربات خوش آمدید\nلطفا گزینه مورد نظر را انتخاب کنید',reply_markup=menu_asli())

@bot.message_handler(func=lambda message: message.text=='بازگشت به منوی اصلی')
def back_to_main_menu(message):
    cid=message.chat.id
    reset_user(cid)
    send_message(cid,'به منوی اصلی بازگشتید.',reply_markup=ReplyKeyboardRemove())
    send_message(cid,'لطفا گزینه مورد نظر را انتخاب کنید',reply_markup=menu_asli())

@bot.callback_query_handler(func=lambda call:True)
def callback_handler(call):
    bot.answer_callback_query(call.id)
    cid=call.message.chat.id
    mid=call.message.message_id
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
        markup.add(KeyboardButton("ارسال لوکیشن ",request_location=True))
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
        send_message(cid, "بازه زمانی گذشته را وارد کنید.\n""فرمت:\n""YYYY-MM-DD,YYYY-MM-DD\n\n""مثال:\n""2024-01-05,2024-01-10")    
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
            
        lat = user_data[cid].get('lat')
        lon = user_data[cid].get('lon')
        if lat is None or lon is None:
            send_message(cid,"ابتدا موقعیت را ارسال کنید.")
            return
        time_range = user_data[cid].get('time_range')  
        
        if data == 'weather_temp':
            api_field = 'temperature_2m_max'
            unit = '°C'
            name = 'دما'
        elif data == 'weather_wind':
            api_field = 'wind_speed_10m_max'
            unit = 'km/h'
            name = 'باد'
        elif data == 'weather_humidity':
            api_field = 'relative_humidity_2m_mean'
            unit = '%'
            name = 'رطوبت'

        result_text = f'📍 موقعیت:\n{lat},{lon}\n'
        try:
            if time_range == 'future':
                days = user_data[cid].get('future_days', 7)
                result_text += f'\n⏳ بازه زمانی: {days} روز آینده\n'
                data_api = get_weather_forecast(lat, lon, days)
            else:
                start = user_data[cid]['start_date']
                end = user_data[cid]['end_date']
                result_text += f'\n⏳ بازه زمانی: {start} تا {end}\n'
                data_api = get_weather_history(lat, lon, start, end)
            
            daily = data_api.get('daily', {})
            dates = daily.get('time', [])
            values = daily.get(api_field, [])  

            for i in range(len(dates)):
                result_text += f'\n📆 {dates[i]}\n{name}: {values[i]} {unit}\n'

            send_message(cid, result_text, reply_markup=back_to_main_keyboard())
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
        user_data[cid]['days']=days

        lat = user_data[cid].get('lat')
        lon = user_data[cid].get('lon')
        if lat is None or lon is None:
            send_message(cid,"ابتدا موقعیت را ارسال کنید.")
            return
        radius=user_data[cid]['radius']
        send_message(cid, " در حال دریافت داده های آتش.....\nدریافت اطلاعات ممکن است کمی زمانبر باشد")

        fires=get_firms_data(days)

        if not fires:
            send_message(cid, " خطا در دریافت داده از FIRMS", reply_markup=back_to_main_keyboard())
            return

        # فقط 5 مورد اول برای تست
        msg=f" نتیجه جستجو ({days} روز گذشته)\n"
        msg+=f" موقعیت: {lat},{lon}\n"
        msg+=f" شعاع: {radius} کیلومتر\n\n"
        msg+="نمونه آتش‌ها:\n\n"

        for f in fires[:5]:
            msg+=f" {f['date']} {f['time']}\n"
            msg+=f"Lat: {f['lat']} | Lon: {f['lon']}\n"
            msg+=f"Brightness: {f['brightness']}\n"
            msg+=f"Confidence: {f['confidence']}\n\n"
        send_message(cid, msg, reply_markup=back_to_main_keyboard())
        reset_user(cid)

    elif data=='back_main':
        reset_user(cid)
        send_message(cid,'بازگشت به منو اصلی',reply_markup=menu_asli())    


@bot.message_handler(func=lambda message: user_steps.get(message.chat.id)=='weather_past_range')
def weather_past_range_handler(message):
    cid=message.chat.id
    text=message.text.strip()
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

    if start_date > end_date:
        send_message(cid," تاریخ شروع باید قبل از تاریخ پایان باشد.")
        return
    user_data.setdefault(cid, {})
    user_data[cid]['start_date']= start_str
    user_data[cid]['end_date']= end_str
    set_state(cid,'weather_variable')
    send_message(cid,"✅ بازه زمانی معتبر است.\n\nحالا متغیر مورد نظر را انتخاب کنید:",
                 reply_markup=weather_variable_keyboard())

@bot.message_handler(content_types=['location'])
def handle_location_gps(message):
    cid=message.chat.id
    lat=message.location.latitude
    lon=message.location.longitude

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

        send_message(cid, "لطفاً بازه زمانی را انتخاب کنید:", reply_markup=markup)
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