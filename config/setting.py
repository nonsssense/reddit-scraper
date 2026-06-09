from db.SQL_QUERIES import *
from dotenv import load_dotenv
import os

load_dotenv(".env.secret")
load_dotenv(".env")

#private config
db_config = os.getenv("DB_CONFIG") # personal setting for DB
headers = os.getenv("PERSONAL_HEADERS") # headers for API wich will be using in request to Reddit server
api_key = os.getenv("OPENAI_API_KEY")

#                                                                         Module settings

#................................ GET_Subreddits_Names.py ......................................
#public config
subreddit_insert_query = SUBREDDIT_INSERT_QUERY # Insert query for db
subreddit_url = os.getenv("SUBREDDIT_URL")  #URL wich will be using in requests
subreddit_batch_size = 200 # size of batches ()


#................................ GET_Posts.py ......................................
#public config
get_posts_select_query = POSTS_SELECT_QUERY
get_posts_insert_query = POSTS_INSERT_QUERY



#................................ GET_Comments.py ......................................
#public config
get_comments_select_query = COMMENTS_SELECT_QUERY
get_comments_insert_query = COMMENTS_INSERT_QUERY
params = {
        'limit':os.getenv('LIMIT_PARAMS'),
        'depth':os.getenv('DEPTH_PARAMS'),
        'sort':os.getenv('SORT_PARAMS'),
        'raw_json':os.getenv('RAW_JSON_PARAMS'),
        }
user_agents = [os.getenv('USER_AGENT1'),os.getenv('USER_AGENT2'),os.getenv('USER_AGENT3')]



#................................ clustering.py ......................................
#public config
cluster_select_query = CLUSTER_SELECT_QUERY
cluster_insert_query = CLUSTER_INSERT_QUERY
second_cluster_select_query = SECOND_CLUSTER_SELECT_QUERY
cluster_update_query = CLUSTER_UPDATE_QURY




#................................ batch_append.py ......................................
#public config
batch_append_select_query = BATCH_APPEND_SELECT_QUERY
batch_append_insert_query = BATCH_APPEND_INSERT_QUERY
second_batch_append_select_query = SECOND_BATCH_APPEND_SELECT_QUERY




#................................ batch_analyze.py ......................................
#public config
batch_analyze_update_query_for_valid = BATCH_ANALYZE_UPDATE_QUERY_FOR_VALID
batch_analyze_update_query_for_invalid = BATCH_ANALYZE_UPDATE_QUERY_FOR_INVALID
batch_analyze_update_query_for_failed = BATCH_ANALYZE_UPDATE_QUERY_FOR_FAILED
batch_analyze_update_query_for_quota_exceeded = BATCH_ANALYZE_UPDATE_QUERY_FOR_QUOTA_EXCEEDED
batch_analyze_select_query = BATCH_ANALYZE_SELECT_QUERY
batch_analyze_update_query_for_analyze = BATCH_ANALYZE_UPDATE_QUERY_FOR_ANALYZE
batch_analyze_update_query_rollback = BATCH_ANALYZE_UPDATE_QUERY_ROLLBACK




#................................ analysis pattern.py ......................................
analysis_pattern_select_query = ANALYSIS_PATTERN_SELECT_QUERY