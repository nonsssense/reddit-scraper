import time
import requests
import psycopg2
from datetime import datetime, timezone
import random
from psycopg2.extras import execute_values

# ....................................... config ....................................
from config.logger import logger
from config.setting import db_config, get_comments_select_query, get_comments_insert_query, params, user_agents


# variables
last_post_id = None
select_query = get_comments_select_query
insert_query = get_comments_insert_query
params = params
USER_AGENTS = user_agents
insert_count = 0

# setup logger
log = logger("get_posts")

# read last checked post_id, and start from there
try:
    with open('../progress.txt', 'r') as f:
        last_post_id = f.read().strip()
        log.info('Resuming after post | last_post_id: %d', last_post_id)
except FileNotFoundError:
    log.warning('No progress file found, creating new one')


# connecting to DB
conn = psycopg2.connect(db_config)
cur = conn.cursor()

cur.execute(select_query) # Take part of title, text, post, id - for searching comments

posts_dataset = cur.fetchall() #list of tuples - had a tuples of string table subreddits_posts


# Create a function that will check each comment for replies to that comment. And load them into a table in the same way -> after which I move on to the next comment (a recursive approach for traversing the entire tree)

session = requests.Session()


batch_comments = [] # list of comments tuples
batch_size = 5000

last_request = 0
def rate_limit():
    global last_request
    interval = random.uniform(2.8,3.5)
    now = time.time()

    wait = interval - (now - last_request)
    if wait > 0:
        time.sleep(wait)

    last_request = time.time()




#------------------------------------------------------------PRE REFACT OLD----------------------------------------------------------------------------------
#def fetch_more(children_ids, post):
#    more_url = "https://api.reddit.com/api/morechildren"
#    more_params = {
#        "link_id": f"t3_{post}",
#        "children": ",".join(children_ids[:10]),
#        "api_type": "json"
#    }
#    try:
#        rate_limit()
#        r = session.get(more_url, params=more_params, headers=headers, timeout=30)
#    except requests.exceptions.RequestException:
#        print('Error in function fetch_more: except requests.exceptions.RequestException:')
#        return []
#
#    if r.status_code == 429:
#        retry = int(r.headers.get("Retry-After", 180))
#        print(f"Rate limit. Sleep {retry}s")
#        time.sleep(retry)
#        return []
#
#    if r.status_code != 200:
#        print(f'Error in function fetch_more: status_code: {r.status_code}')
#        return []
#    try:
#        data = r.json() # Если есть ответ. Получаем json
#    except ValueError:
#        return []
#
#    print(f'One more comment done. Time: {datetime.now()}')
#    return data.get("json", {}).get("data", {}).get("things", [])
#----------------------------------------------------------------------------------------------------------------------------------------------




post_with_more = set()
def get_replies(replies, post): # comment['replies']
    global batch_comments

    if replies and isinstance(replies, dict):
        replies_set = replies['data']['children']

        for reply in replies_set: # each reply -> dictionary object, which has the same attributes and properties as the comment object.
            if reply['kind'] == 't1':
                reply_data = reply['data']
                batch_comments.append((
                            reply_data.get('id'),
                            post,
                            reply_data.get('body'),
                            reply_data.get('author'),
                            reply_data.get('score'),
                            datetime.fromtimestamp(reply_data.get('created_utc', 0), tz=timezone.utc),
                            reply_data.get('parent_id')))
                #print(f'Get replies. And added to [batch_comments]. Time:{datetime.now()}')
                try:
                    get_replies(reply_data['replies'], post)
                except RecursionError:
                    continue
                query_insert(post)
            elif reply['kind'] == 'more':
                post_with_more.add(post)
                continue
                #more = reply['data']

                #if more['count'] > 100:
                #    continue

                #more_comments = fetch_more(more["children"], post)

                #for m_comments in more_comments:
                #    if m_comments['kind'] != 't1':
                #        continue
                #
                #    comments = m_comments['data']

                #    batch_comments.append((
                 #       comments.get('id'),
                  #      post,
                   #     comments.get('body'),
                    #    comments.get('author'),
                     #   comments.get('score'),
                      #  datetime.fromtimestamp(comments.get('created_utc', 0), tz=timezone.utc),
                       # comments.get('parent_id')
                    #))

                    #query_insert()

total_comments = 0
def query_insert(current_post_id):
    global batch_comments
    global total_comments
    global insert_count
    if len(batch_comments) >= batch_size:
        total_comments += len(batch_comments)
        execute_values(cur, insert_query, batch_comments)
        conn.commit()
        log.info('Insert batch | count: %d | total_count: %d', insert_count, total_comments)
        insert_count += 1
        batch_comments.clear()

        with open('../progress.txt', 'w') as f:
            f.write(str(current_post_id))



def insert_batch(values, post):
    global batch_comments
    if len(values) < 2:
        return
    for comments in values[1]['data']['children']:
        if comments['kind'] != 't1':
            continue

        comment = comments['data']

        batch_comments.append((
                    comment.get('id'),
                    post,
                    comment.get('body'),
                    comment.get('author'),
                    comment.get('score'),
                    datetime.fromtimestamp(comment.get('created_utc', 0), tz=timezone.utc),
                    comment.get('parent_id'))) # Parent_ID points to either a comment or a post. It's not that important to me. The most important thing is that a reply to a comment and a commentary are the same entity, both related to the same post.

        replies = comment.get('replies')
        if replies:
            get_replies(replies, post)
        query_insert(post)



start_time = datetime.now()
i = 0
first_commit = datetime.now()

skip = last_post_id is not None

for post_tuple in posts_dataset:
    post_id = post_tuple[0]

    if skip:
        if post_id == last_post_id:
            skip = False
        else:
            continue

    i += 1
    if i % 10 == 0:
        perc = i/len(posts_dataset)
        log.info('Processed: %d posts', perc )



#-----------------------------------------------------------------------------------------------------------------
    #if i % 1000 == 0:
        #conn.commit()
        #print(f'commit time: {datetime.now()}. Разница между последним коммитом: {datetime.now() - start_time}')
       #first_commit = datetime.now()

        #if post_with_more:
            #for post in post_with_more:
                #cur.execute("UPDATE subreddits_posts SET has_more_comments = TRUE WHERE reddit_post_id = %s",
                            #(post,))
            #conn.commit()
            #print(f'Marked {len(post_with_more)} posts with more comments')
           # post_with_more.clear()
    # -----------------------------------------------------------------------------------------------------------------



    url = f'https://www.reddit.com/comments/{post_id}.json'
    headers = {"User-Agent": random.choice(USER_AGENTS), "Accept-Encoding": "gzip"}
    try:
        rate_limit()
        response = session.get(url, params=params, headers=headers, timeout=30)
    except requests.exceptions.ReadTimeout:
        continue
    except requests.exceptions.ConnectionError:
        time.sleep(5)
        continue

    if response.status_code == 200:
        try:
            data = response.json()
        except ValueError:
            continue
        insert_batch(data, post_id)

    elif response.status_code == 429:
        log.warning('status: 429')
        time.sleep(random.randint(180,420))

    elif response.status_code in (403,404):
        continue

    else:
        log.warning('status: %d', response.status_code)




if batch_comments:
    execute_values(cur, insert_query, batch_comments)
    conn.commit()

    log.info('Final insert batch | Number of insert: %d', insert_count)
    dur_time = datetime.now() - start_time
    log.info('duration: %d', dur_time
             )
if post_with_more:
    for post_id in post_with_more:
        cur.execute("UPDATE subreddits_posts SET has_more_comments = TRUE WHERE reddit_post_id = %s",(post_id,))
    conn.commit()
    log.info('Last update for "has_more_comments" ')

