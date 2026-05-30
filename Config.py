import os
from dotenv import load_dotenv

load_dotenv()
database_name=os.environ.get('database')
database_config={'host': os.environ.get('db_host'),'user': os.environ.get('db_user'),'password': os.environ.get('db_password')}

API_TOKEN=os.environ.get('API_TOKEN')
MAP_KEY=os.environ.get('MAP_KEY')