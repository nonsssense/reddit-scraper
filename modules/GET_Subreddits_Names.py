import requests
import string
import time
import psycopg2
from psycopg2.extras import execute_values
from config.logger import logger

# .............................. config ...........................
from config.setting import db_config, headers, subreddit_insert_query, subreddit_url, subreddit_batch_size

# setup a logger
log = logger("get_posts")


# connect to DB
conn = psycopg2.connect(db_config)
cur = conn.cursor()
log.info('DB connected')


# variables
letters = string.ascii_lowercase
queries = []
queries += list(letters)
total = 0
for a in letters:
    for b in letters:
        queries.append(a + b)

batch = []

# Start cycle of requests to Reddit servers
log.info("Started | queries: %d", len(queries))
for q in queries:
    try:
        req = requests.get(subreddit_url, params={"q": q, "limit": 100}, headers=headers)

        if req.status_code == 429:
            log.warning("Rate limit (429) | waiting: 60 sec | status code: %d", req.status_code)
            time.sleep(60)
            continue

        if req.status_code != 200:
            log.warning("Error | waiting: 10 sec | status code: %d", req.status_code)
            time.sleep(10)
            continue

        data = req.json()

        for child in data["data"]["children"]:

            name = child["data"]["display_name"]

            batch.append((name,))

        # batch insert
        if len(batch) >= subreddit_batch_size:

            execute_values(cur, subreddit_insert_query, batch)
            conn.commit()

            log.info("Inserted batch | length of batch: %d", len(batch))

            total += len(batch)
            # drop batch after inserted
            batch = []

        time.sleep(3)
    except Exception as e:

        log.error("Error: %s", e)
        time.sleep(5)

if batch:
    execute_values(cur, subreddit_insert_query, batch)
    conn.commit()

    log.info("Inserted final batch | lenght of batch: %d", len(batch))
    total += len(batch)

# --------------------

cur.close()
conn.close()
log.info("Finished | total inserted: %d", total)