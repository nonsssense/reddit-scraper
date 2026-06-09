import csv
import psycopg2
from config.logger import logger
# ....................................... config ....................................
from config.setting import db_config, analysis_pattern_select_query

#logger setup
log = logger('get_posts')

#db
conn = psycopg2.connect(db_config)
cur = conn.cursor()
cur.execute(analysis_pattern_select_query)


log.info('select')
post_data = cur.fetchall() # tuple
log.info('posts data')
with open('posts.csv', 'w', encoding='utf-8', newline='') as csvfile:
    csv_writer = csv.writer(csvfile)
    csv_writer.writerow(post_data)
    for row in post_data:
        csv_writer.writerow(row)

conn.close()
