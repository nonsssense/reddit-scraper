import psycopg2
from psycopg2.extras import RealDictCursor
import numpy as np
import hdbscan
from collections import Counter
from openai import OpenAI
from psycopg2.extras import execute_values
import time
from config.logger import logger

# ....................................... config ....................................
from config.setting import cluster_select_query, db_config, api_key, cluster_insert_query, second_cluster_select_query, cluster_update_query

# logger setup
log = logger("get_posts")

# DB settings
conn = psycopg2.connect(db_config)
cur = conn.cursor(cursor_factory=RealDictCursor)
cur.execute(cluster_select_query)


# comments data frame
comments_df = cur.fetchall()


# Step 1. Compiling an |object| containing the text in the post bundle and the main comments (which will then be transferred to the df documents), that is, forming a document for clustering

# Iterate through posts - and get all of them filtered comments
MAX_TOTAL_CHARS = 2000
MAX_COMMENTS_CHARS = 1200
documents = []

for row in comments_df:
    post_text = (row['title'] or '') + " " + (row['post_body'] or '')
    comments_text = (row['comments_text'] or '')

    comments_text = comments_text[:MAX_COMMENTS_CHARS]
    text = post_text + " " + comments_text
    text = text[:MAX_TOTAL_CHARS]

    documents.append({
        "post_id": row['post_id'],
        "text": text
    })

#Step 2. Function for obtaining vector representation

client = OpenAI(api_key=api_key)


def get_embedding(texts, retries=3): # restriction for retries
    for attempt in range(retries):
        try:
            response = client.embeddings.create(
                input=texts,
                model='text-embedding-3-small',
            )
            return [item.embedding for item in response.data]

        except Exception as e:
            log.warning('Exception: %s | Retry Attempt: %d', e, attempt)
            time.sleep(2)

    raise Exception("Failed after retries")

# BATCH SIZE
batch_size = 50


for i in range(0, len(documents), batch_size):
    batch = documents[i:i+batch_size]

    try:
        texts = [doc["text"] for doc in batch]
        embeddings = get_embedding(texts)

        if len(embeddings) != len(texts):
            raise ValueError("embedding count mismatch")

        values = []

        for doc, emb in zip(batch, embeddings):
            if len(emb) != 1536:
                continue  # пропускаем кривые

            values.append((doc["post_id"], doc["text"], emb))

    except Exception as e:
        log.error('EMBER ERROR on %d batch. ERROR: %s', i, e)
        continue

    try:
        execute_values(cur, cluster_insert_query, values)
        conn.commit()
        print(f"[OK] batch {i}")

    except Exception as e:
        conn.rollback()
        print(f"[DB ERROR] batch {i}: {e}")
        continue

log.info('Start Clustering')


# 1. Load embeddings back from the database

cur.execute(second_cluster_select_query)
rows = cur.fetchall()
len_of_rows = len(rows)

log.info('Loaded: %d rows for clustering', len_of_rows)


# 2. prepare a list(massive)
X = []
valid_rows = []

for row in rows:
    emb = row["embedding"]

    if emb and len(emb) == 1536:
        X.append(emb)
        valid_rows.append(row)

X = np.array(X) #numpy array
print(f"Valid embeddings: {len(X)}")

# 3. start of HDBSCAN
clusterer = hdbscan.HDBSCAN(
    min_cluster_size=15,
    metric='euclidean'
)

labels = clusterer.fit_predict(X)
log.info('Finished Clustering')

# 4. look at the distribution
counts = Counter(labels)

log.info('Top clusters:')
for k, v in counts.most_common(10):
    log.info('Cluster %s: %s', k, v)

# 5. attach labels
for row, label in zip(valid_rows, labels):
    row["cluster"] = int(label)

# 6. take the largest cluster (except -1)
clusters_sorted = sorted(
    [(k, v) for k, v in counts.items() if k != -1],
    key=lambda x: x[1],
    reverse=True
)

if not clusters_sorted:
    log.error('Cluster not found')
else:
    target_cluster = clusters_sorted[0][0]

    cluster_docs = [r for r in valid_rows if r["cluster"] == target_cluster]

    log.info('Cluster Selected: %s | Size: %d', target_cluster, len(cluster_docs))

    # 7. output of examples
    for i, doc in enumerate(cluster_docs[:10]):
        log.info('Cluster %s: %s', i, doc["body"][:500])


log.info('Saving clusters to DB')


update_query = cluster_update_query
batch_size_update = 1000
update_values = []


for row, label in zip(valid_rows, labels):
    update_values.append((int(label), row["post_id"]))

    # batch update
    if len(update_values) >= batch_size_update:
        for val in update_values:
            cur.execute(update_query, val)
        conn.commit()
        log.info('Updated %s rows', len(update_values))
        update_values = []

# rest
if update_values:
    for val in update_values:
        cur.execute(update_query, val)
    conn.commit()
    log.info('Final update %s rows', len(update_values))

log.info('Finished Clustering')



