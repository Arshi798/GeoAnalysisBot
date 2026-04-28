import os
from dotenv import load_dotenv

load_dotenv()

# Database Name
database_name = 'geobox_db'

# Database Config
database_config = {
    'host': os.environ.get('db_host'),
    'user': os.environ.get('db_user'),
    'password': os.environ.get('db_password')
}
