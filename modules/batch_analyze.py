import json
import time
import psycopg2
from openai import OpenAI
from ai_prompts.promts import general_promt
from dotenv import load_dotenv
import os
from config.logger import logger

# ....................................... config ....................................
from config.setting import (db_config, api_key, batch_analyze_update_query_for_valid, batch_analyze_update_query_for_invalid,
                            batch_analyze_update_query_for_failed, batch_analyze_update_query_for_quota_exceeded, batch_analyze_select_query, batch_analyze_update_query_for_analyze, batch_analyze_update_query_rollback)

# logger setup
log = logger('get_posts')

# connecting to OPENAI
client = OpenAI(api_key=api_key)

# connecting to DB
conn = psycopg2.connect(db_config)
cur = conn.cursor()


def get_analyze(batch_text, prompt, retries=3):
    log.info('Start get_analyze')
    log.info('text length %d', len(batch_text))

    for attempt in range(retries):
        log.info('Attempt: %d', attempt+1/retries)

        try:
            response = client.responses.create(
                model="gpt-5-mini",
                input=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": batch_text}
                ],
            )
            text = response.output_text

            if not text:
                log.info('empty text')
                return {
                    "status": "error",
                    "error": "empty_response",
                    "raw": None
                }

            try:
                parsed = json.loads(text)
                log.info('JSON parsed')
                return {
                    "status": "valid",
                    "data": parsed,
                    "raw": text
                }

            except json.JSONDecodeError:
                log.error('invalid json')
                log.info('RAW: %s', text[:500])
                return {
                    "status": "invalid_json",
                    "error": "json_decode_error",
                    "raw": text
                }

        except Exception as e:
            error_str = str(e)
            log.warning('EXCEPTION: %s', error_str)

            if "quota" in error_str.lower() or "insufficient" in error_str.lower():
                log.info('quota exceeded')
                return {
                    "status": "quota_exceeded",
                    "error": error_str,
                    "raw": None
                }

            if attempt < retries - 1:
                sleep_time = 2 ** attempt
                time.sleep(sleep_time)
                continue

            log.info('final error')

            return {
                "status": "error",
                "error": error_str,
                "raw": None
            }
    return log.error('get_analyze returned an error')

# --------------------------------------------------------------- эти функции нужно обьеденить в одну, они отвечают за один и тот же функционал -------------------------------
def save_valid_result(batch_id, parsed_data, raw_text):
    log.info('saving valid batch %d', batch_id)
    cur.execute(batch_analyze_update_query_for_valid, (
        json.dumps(parsed_data),
        raw_text,
        batch_id
    ))


def save_invalid_json(batch_id, raw_text):
    log.info('saving invalid batch %d', batch_id)
    cur.execute(batch_analyze_update_query_for_invalid, (raw_text, batch_id))


def save_failed(batch_id, error_text):
    log.info('saving failed batch %d', batch_id)
    cur.execute(batch_analyze_update_query_for_failed, (error_text, batch_id))


def save_quota_exceeded(batch_id, error_text):
    log.info('saving quota exceeded batch %d', batch_id)
    cur.execute(batch_analyze_update_query_for_quota_exceeded, (error_text, batch_id))
#-------------------------------------------------------------------------------------------------------------------------------------------------------------------------

# Batch loading
log.info('loading batches...')


# select batches from db
cur.execute(batch_analyze_select_query)
batches = cur.fetchall()

log.info('total batches: %d', len(batches))
log.info('start batch analyze')

#variables
start_time = time.time()
total_batches = len(batches)
processed = 0


for i, (batch_id, cluster_id, body) in enumerate(batches, 1):
    log.info('Batch: %d | id: %d', i/len(batches), batch_id)
    batch_start = time.time()

    try:
        cur.execute(batch_analyze_update_query_for_analyze, (batch_id,))
        conn.commit()

        result = get_analyze(body, general_promt)
        log.info('result status: %s', result["status"])

        if result["status"] == "valid":
            save_valid_result(batch_id, result["data"], result["raw"])

        elif result["status"] == "invalid_json":
            save_invalid_json(batch_id, result["raw"])

        elif result["status"] == "quota_exceeded":
            save_quota_exceeded(batch_id, result["error"])
            conn.commit()
            log.info('stop pipeline')
            break

        else:
            save_failed(batch_id, result["error"])

        conn.commit()
        log.info('commited')

    except Exception as e:
        log.info('Failed | Error: %s', str(e))
        conn.rollback()
        cur.execute(batch_analyze_update_query_rollback, (str(e), batch_id))
        conn.commit()

    batch_time = time.time() - batch_start
    processed += 1

    avg_time = (time.time() - start_time) / processed
    remaining = total_batches - processed
    eta = remaining * avg_time

    log.info('Batch time: %s', batch_time)
    log.info('Avg time: %s', avg_time)
    log.info('Processed: %d', processed/total_batches)
    log.info('ETA: %s min', eta/60)


log.info('DONE')

cur.close()
conn.close()