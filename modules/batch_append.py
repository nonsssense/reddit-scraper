import psycopg2

# ....................................... config ....................................
from config.setting import db_config, batch_append_select_query, batch_append_insert_query, second_batch_append_select_query

# DB setup
conn = psycopg2.connect(db_config)
cur = conn.cursor()

# get clusters
cur.execute(batch_append_select_query)
clusters = cur.fetchall()

# variables
batch_size = 15
MAX_CHARS = 18000
MAX_DOC_CHARS = 1200


def insert_batch(cluster_id, docs_batch):
    body = "\n\n".join(docs_batch)

    cur.execute(batch_append_insert_query, (cluster_id, body, len(docs_batch)))
    conn.commit()


# main cycle
for row in clusters:
    cluster_id = row[0]

    cur.execute(second_batch_append_select_query, (cluster_id,))

    docs = cur.fetchall()

    docs_batch = []
    current_chars = 0

    for doc in docs:
        text = doc[0]

        # cutting large documents
        if len(text) > MAX_DOC_CHARS:
            parts = [text[i:i+MAX_DOC_CHARS] for i in range(0, len(text), MAX_DOC_CHARS)]
        else:
            parts = [text]

        # process each part as a separate document
        for part in parts:

            # If we exceed the limits -> we send a batch.
            if (
                len(docs_batch) >= batch_size or
                current_chars + len(part) > MAX_CHARS
            ):
                insert_batch(cluster_id, docs_batch)
                docs_batch = []
                current_chars = 0

            docs_batch.append(part)
            current_chars += len(part)

    # rest
    if docs_batch:
        insert_batch(cluster_id, docs_batch)