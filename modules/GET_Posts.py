# import
import requests
import psycopg2
import time
from psycopg2.extras import execute_values
from datetime import datetime, timezone
import random
from config.logger import logger

# ............................ config ..........................
from config.setting import db_config, get_posts_select_query, get_posts_insert_query, headers


# variables
code_start_run = datetime.now()
insert_query = get_posts_insert_query
select_query = get_posts_select_query
posts_batch = [] # list of tuples ( where every tuple - is complete ordered information about posts in full relation to the structure of the sub_reddits_posts table (object = post))
batch_size = 500

# logger setup
log = logger("get_posts")


#                                                                         First task is get list of subreddits names

# Connecting to DB

conn = psycopg2.connect(db_config)
cur = conn.cursor()
cur.execute(select_query)
rows = cur.fetchall() # "rows" store rows from query


# a function that reads a file and generates information about a post and writes it
def get_value_from_json(json_data, sub_id): # (When I receive data when the batch size is full, I will immediately download it.)
    global posts_batch

    for post in json_data['data']['children']:
        data = post['data']

        posts_batch.append((
            data['id'], # reddit_post_id
            sub_id, # subreddit_id -- FOREIGN KEY
            data['title'],
            data.get('selftext'),
            data['author'],
            data['score'],
            datetime.fromtimestamp(data['created_utc'], tz=timezone.utc),
        ))

        if len(posts_batch) >= batch_size:
            execute_values(cur, insert_query, posts_batch)
            conn.commit()

            log.info('Insert batch | length: %d', len(posts_batch))

            posts_batch = []

session = requests.Session()

for subreddit_id, subreddit_name in rows:
    # setting restrictions for reading pages
    after_value = None
    max_page = 10
    cur_page = 1

    while cur_page <= max_page:

        params = {'limit': 100,
                  'after': after_value}
        url = f'https://www.reddit.com/r/{subreddit_name}/new.json'

        req = session.get(url, params=params, headers=headers)
        if req.status_code == 200:
            json_data = req.json()  # store page
            get_value_from_json(json_data, subreddit_id)
            cur_page += 1
            after_value = json_data['data']['after']
        elif req.status_code == 429:

            log.warning('Rate limit exceeded | status_code: %d | sleep: 120sec', req.status_code)
            time.sleep(120)
            continue
        else:
            log.warning('status code: %d', req.status_code)

        if after_value == None:
            break
        time.sleep(random.uniform(0.2,0.5))

# Insert final batch
if posts_batch:
    execute_values(cur, insert_query, posts_batch)
    conn.commit()
    log.info('Insert final batch | length: %d', len(posts_batch))
    total_time = datetime.now() - code_start_run
    log.ingo('Total time: %d', total_time)



