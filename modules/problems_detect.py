# За что отвечает модуль ?:


import json
import time
import psycopg2
from openai import OpenAI

# imports for pdf
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm

from datetime import datetime
import faulthandler
import math
import traceback
import re

from services.pdf import PDFservice

faulthandler.enable()

# ....................................... config ....................................
from config.setting import db_config, api_key
from config.logger import logger


#database setup
conn = psycopg2.connect(db_config)

#openai setup
client = OpenAI(api_key=api_key)


#variables
TARGET_CLUSTERS = [40, 41, 35, 37, 39, 34]   # personal list
BATCH_SIZE      = 20                          # count of problems for cluster


#logger
log = logger('get_posts')


#promts
from ai_prompts.promts import PASS1_PROMPT, PASS2_PROMPT


#general functions
def now():
    return time.strftime("%H:%M:%S")

def trim_text(value, limit=250):
    if value is None:
        return ""
    s = str(value).strip()
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def safe_int(value, default=1):
    try:
        return int(value)
    except Exception as e:
        log.error('Error: %s',e)
        return default

# problem normalization function for a convenient format
def normalize_problem(p):
    if not isinstance(p, dict):
        p = {}

    mention_count = safe_int(p.get("mention_count") or p.get("problem_mentions") or 1, 1)
    metrics = p.get("signal_metrics") if isinstance(p.get("signal_metrics"), dict) else {}

    batch_mentions = safe_int(metrics.get("batch_mentions") or 1, 1)
    problem_mentions = safe_int(metrics.get("problem_mentions") or mention_count, mention_count)
    unique_documents = safe_int(metrics.get("unique_documents") or 0, 0)
    if unique_documents <= 0:
        unique_documents = max(1, min(batch_mentions, problem_mentions))

    signal = str(p.get("signal_strength") or "").lower().strip()
    if signal not in {"high", "medium", "low"}:
        if mention_count >= 6:
            signal = "medium"
        else:
            signal = "low"

    return {
        "title": trim_text(p.get("title"), 180),
        "description": trim_text(p.get("description"), 500),
        "context": trim_text(p.get("context"), 300),
        "who_is_affected": trim_text(p.get("who_is_affected"), 220),
        "current_solutions": trim_text(p.get("current_solutions"), 260),
        "why_solutions_fail": trim_text(p.get("why_solutions_fail"), 260),
        "evidence_summary": trim_text(
            p.get("evidence_summary") or p.get("evidence"), 500
        ),
        "signal_strength": signal,
        "signal_metrics": {
            "batch_mentions": batch_mentions,
            "problem_mentions": problem_mentions,
            "unique_documents": unique_documents,
        },
    }


def normalize_result_data(data, cluster_id=None):
    if isinstance(data, list):
        data = {"problems": data}
    if not isinstance(data, dict):
        data = {"problems": []}

    problems = data.get("problems")
    if not isinstance(problems, list):
        problems = []

    cleaned = dict(data)
    cleaned["problems"] = [normalize_problem(p) for p in problems if isinstance(p, dict)]

    if cluster_id is not None:
        cleaned["cluster_id"] = cluster_id

    return cleaned


def collect_response_text(response):
    text = getattr(response, "output_text", None)
    if text:
        return text

    chunks = []
    for item in getattr(response, "output", []) or []:
        if getattr(item, "type", None) == "message":
            for content in getattr(item, "content", []) or []:
                if getattr(content, "type", None) == "output_text":
                    t = getattr(content, "text", None)
                    if t:
                        chunks.append(t)
    return "".join(chunks).strip()


def extract_json(text):
    if not text:
        return None

    s = text.strip()

    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s)

    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    start = None
    stack = []
    in_string = False
    escape = False

    for i, ch in enumerate(s):
        if start is None:
            if ch in "{[":
                start = i
                stack = [ch]
                in_string = False
                escape = False
            continue

        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()
                if not stack:
                    candidate = s[start : i + 1]
                    try:
                        return json.loads(candidate)
                    except json.JSONDecodeError:

                        return None

    return None

def ensure_table(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS cluster_analysis (
                id                  SERIAL PRIMARY KEY,
                cluster_id          INTEGER NOT NULL,
                pass                INTEGER NOT NULL,
                batch_index         INTEGER,
                status              VARCHAR(20) DEFAULT 'pending',
                input_problem_count INTEGER,
                result_json         JSONB,
                raw_response        TEXT,
                error               TEXT,
                created_at          TIMESTAMP DEFAULT NOW(),
                processed_at        TIMESTAMP
            )
        """)
        conn.commit()

def get_problems_for_cluster(conn, cluster_id):
    # get all problems from document_batches cluster for future analyze
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                problem->>'title'              AS title,
                problem->>'description'        AS description,
                problem->>'context'            AS context,
                problem->>'who_is_affected'    AS who_is_affected,
                problem->>'current_solutions'  AS current_solutions,
                problem->>'why_solutions_fail' AS why_solutions_fail,
                problem->>'evidence'           AS evidence,
                problem->>'confidence'         AS confidence,
                (problem->>'mention_count')::int AS mention_count
            FROM document_batches db,
                 jsonb_array_elements(db.result_json->'problems') AS problem
            WHERE db.status = 'done'
              AND db.result_json->>'is_relevant' = 'true'
              AND db.cluster_id = %s
        """, (cluster_id,))
        rows = cur.fetchall()

    keys = ['title','description','context','who_is_affected',
            'current_solutions','why_solutions_fail','evidence',
            'confidence','mention_count']
    return [dict(zip(keys, row)) for row in rows]


def get_pass1_results(conn, cluster_id):
    #Собрать все проблемы из pass=1 результатов.
    with conn.cursor() as cur:
        cur.execute("""
            SELECT result_json
            FROM cluster_analysis
            WHERE cluster_id = %s AND pass = 1 AND status = 'done'
            ORDER BY batch_index
        """, (cluster_id,))
        rows = cur.fetchall()

    problems = []
    for (rj,) in rows:
        if rj and 'problems' in rj:
            problems.extend(rj['problems'])
    return problems


def already_done(conn, cluster_id, pass_num, batch_index=None):
    with conn.cursor() as cur:
        if batch_index is None:
            if pass_num == 2:
                cur.execute("""
                    SELECT 1
                    FROM cluster_analysis
                    WHERE cluster_id=%s
                      AND pass=%s
                      AND status='done'
                      AND COALESCE(jsonb_array_length(result_json->'problems'), 0) > 0 
                    LIMIT 1
                """, (cluster_id, pass_num))
            else:
                cur.execute("""
                    SELECT 1
                    FROM cluster_analysis
                    WHERE cluster_id=%s
                      AND pass=%s
                      AND status='done'
                    LIMIT 1
                """, (cluster_id, pass_num))
        else:
            cur.execute("""
                SELECT 1
                FROM cluster_analysis
                WHERE cluster_id=%s
                  AND pass=%s
                  AND batch_index=%s
                  AND status='done'
                LIMIT 1
            """, (cluster_id, pass_num, batch_index))
        return cur.fetchone() is not None


def save_result(conn, cluster_id, pass_num, batch_index, result, input_count):
    with conn.cursor() as cur:
        if result["status"] == "valid":
            clean_data = normalize_result_data(
                result["data"],
                cluster_id=cluster_id if pass_num == 2 else None,
            )
            cur.execute("""
                INSERT INTO cluster_analysis
                    (cluster_id, pass, batch_index, status, input_problem_count,
                     result_json, raw_response, processed_at)
                VALUES (%s,%s,%s,'done',%s,%s::jsonb,%s,NOW())
            """, (
                cluster_id,
                pass_num,
                batch_index,
                input_count,
                json.dumps(clean_data, ensure_ascii=False),
                result["raw"],
            ))
        else:
            cur.execute("""
                INSERT INTO cluster_analysis
                    (cluster_id, pass, batch_index, status, input_problem_count,
                     error, processed_at)
                VALUES (%s,%s,%s,'failed',%s,%s,NOW())
            """, (
                cluster_id,
                pass_num,
                batch_index,
                input_count,
                result.get("error", "unknown"),
            ))
        conn.commit()

# ── helpers ───────────────────────────────────────────────────────────────────

def chunk(lst, size):
    for i in range(0, len(lst), size):
        yield lst[i:i+size]


def format_problems(problems):
    lines = []
    for i, p in enumerate(problems, 1):
        lines.append(f"### Problem {i}")
        for key in (
            "title",
            "description",
            "context",
            "who_is_affected",
            "current_solutions",
            "why_solutions_fail",
            "mention_count",
        ):
            val = p.get(key)
            if val is not None and val != "":
                lines.append(f"{key.replace('_', ' ').title()}: {trim_text(val, 240)}")
        lines.append("")
    return "\n".join(lines)

def est_tokens(text: str) -> int:
    # грубая оценка, достаточно для логов
    return max(1, len(text) // 4)

def call_llm(prompt_text, retries=2, timeout_s=60, max_output_tokens=1400):
    for attempt in range(retries):
        try:
            log.info(f"LLM call (attempt {attempt + 1})...")
            log(f"Prompt size: {len(prompt_text)} chars | ~{max(1, len(prompt_text)//4)} tokens")

            response = client.responses.create(
                model="gpt-5-mini",
                input=prompt_text,
                reasoning={"effort": "minimal"},
                max_output_tokens=max_output_tokens,
                timeout=timeout_s,
            )

            text = collect_response_text(response)

            if not text:
                return {"status": "error", "error": "empty_response", "raw": None}

            parsed = extract_json(text)

            if parsed is None:
                log("⚠️ JSON decode error")
                return {"status": "invalid_json", "error": "json_decode_error", "raw": text}

            if isinstance(parsed, list):
                parsed = {"problems": parsed}

            return {
                "status": "valid",
                "data": normalize_result_data(parsed),
                "raw": text,
            }
        except Exception as e:

            err = str(e)
            log(f"⚠️ LLM exception: {err}")

            lower = err.lower()
            if "timed out" in lower or "timeout" in lower:
                return {"status": "timeout", "error": err, "raw": None}
            if "quota" in lower or "insufficient" in lower:
                return {"status": "quota_exceeded", "error": err, "raw": None}

            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue

            return {"status": "error", "error": err, "raw": None}
    return None # ЗДЕСЬ НУЖНО ПЕРЕПИСАТЬ ВОЗВРАТ ЗНАЧЕНИЯ

def get_best_cluster_payload(conn, cluster_id):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT result_json
            FROM cluster_analysis
            WHERE cluster_id = %s
              AND pass = 2
              AND status = 'done'
            ORDER BY id DESC
            LIMIT 1
        """, (cluster_id,))
        row = cur.fetchone()

    if row and row[0] and isinstance(row[0], dict):
        data = row[0]
        if data.get("problems"):
            return normalize_result_data(data, cluster_id=cluster_id)

    pass1 = get_pass1_results(conn, cluster_id)
    if pass1:
        return {
            "cluster_id": cluster_id,
            "problems": [normalize_problem(p) for p in pass1],
            "source": "pass1_fallback",
        }

    raw = get_problems_for_cluster(conn, cluster_id)
    if raw:
        return {
            "cluster_id": cluster_id,
            "problems": [normalize_problem(p) for p in raw],
            "source": "raw_db",
        }

    return None

# ── Analysis ──────────────────────────────────────────────────────────────────

class ClusterAnalysis:
    def __init__(self, conn, cluster_id, problems):
        self._conn = conn
        self._cluster_id = cluster_id
        self._problems = problems


    # ClusterAnalysis contains methods for analysis reddit database for search problems

    def step1(self):
        initial_batches = list(chunk(self._problems, BATCH_SIZE))
        pending = [((i + 1) * 1000, batch) for i, batch in enumerate(initial_batches)]

        log.info('Step 1: %d problems split into %d batches', len(self._problems), len(pending))

        while pending:
            batch_index, batch = pending.pop(0)

            # Skip batches that have already been processed successfully
            if already_done(self._conn, self._cluster_id, 1, batch_index):
                log.info('Batch %d alredy done -> skip', batch_index)
                continue

            log.info("Batch %d START %d problems)", batch_index, len(batch))
            t0 = time.time()

            #First LLM call
            formatted = format_problems(batch)
            prompt = PASS1_PROMPT.replace("{input}", formatted)
            result = call_llm(prompt, retries=2, timeout_s=60, max_output_tokens=1200)

            dt = round(time.time() - t0, 2)

            log.info('Batch %d DONE -> status: %s', batch_index, result['status'])

            if result["status"] == "valid":
                save_result(self._conn, self._cluster_id, 1, batch_index, result, len(batch))
                time.sleep(1)
                continue

            is_split_candidate = result["status"] in {"timeout", "invalid_json", "error"}
            if is_split_candidate and len(batch) > 8:
                mid = len(batch) // 2
                left = batch[:mid]
                right = batch[mid:]

                log.info(f"Batch: %d, split into %d", batch_index, len(left) + len(right))

                pending.insert(0, (batch_index * 10 + 2, right))
                pending.insert(0, (batch_index * 10 + 1, left))
                continue

            log.info('Class ClusterAnalysis: fallback -> saving raw batch as-is')

            fallback = {
                "status": "valid",
                "data": {
                    "problems": [normalize_problem(p) for p in batch]
                },
                "raw": "fallback_raw_batch",
            }
            save_result(self._conn, self._cluster_id, 1, batch_index, fallback, len(batch))
            time.sleep(1)

        self._problems = get_pass1_results(self._conn, self._cluster_id)
        log.info("Step 1 finished")
        return True

    def step2(self):
        if already_done(self._conn, self._cluster_id, 2):
            log.info("Class ClusterAnalysis, function: step2. Alredy done -> skip")
            return

        if not self._problems:
            self._problems = get_problems_for_cluster(self._conn, self._cluster_id)
            self._problems = [normalize_problem(p) for p in self._problems]

            log.info("Class ClusterAnalysis, function: step2. No step1 results, falling back to raw DB problems: %d ", len(self._problems))

        else:
            log.info("Class ClusterAnalysis, function: step2. Merging %d problems", len(self._problems))

        if not self._problems:
            log.info("Class ClusterAnalysis, function: step2. No problem available at all")
            return


        t0 = time.time()

        # Second LLM call
        formatted = format_problems(self._problems)
        prompt = PASS2_PROMPT.replace("{cluster_id}", str(self._cluster_id)).replace("{input}", formatted)
        result = call_llm(prompt, retries=2, timeout_s=60, max_output_tokens=1600)

        # Check status
        if result["status"] == "valid":
            data = result["data"]
            if not isinstance(data, dict) or not data.get("problems"):
                log.info('Class ClusterAnalysis, function: step2. returned empty problems -> using pass1/raw fallback')
                result = {
                    "status": "valid",
                    "data": {
                        "cluster_id": self._cluster_id,
                        "problems": [normalize_problem(p) for p in self._problems],
                    },
                    "raw": "fallback_pass2_empty",
                }

        dt = round(time.time() - t0, 2)
        log.info("Class ClusterAnalysis, function: step2. Status: %s", result["status"])

        if result["status"] != "valid":
            log.info('Class ClusterAnalysis, function: step2. returned error: %s', result.get('error'))


        save_result(self._conn, self._cluster_id, 2, None, result, len(self._problems))


# ── main ──────────────────────────────────────────────────────────────────────
def run_cluster(conn, cluster_id):
    log.info('Run Analysis start')

    problems = get_problems_for_cluster(conn, cluster_id)
    if not problems:
        log.info('Problems not found. Cluster %d', cluster_id)
        return

    log.info('Loaded %d problems from DB', len(problems))

    # Create object ( class ClusterAnalysis ) for analysis cycle
    cluster_object = ClusterAnalysis(conn, cluster_id, problems)
    cluster_object.step1()
    cluster_object.step2()


    log.info("Cluster: %d , Done", cluster_id)

def main():

    log.info("Testing OpenAI connection...")

    try:
        test = client.responses.create(
            model="gpt-5-mini",
            input="say ok",
            timeout=10
        )
    except Exception as e:
        log.error('OPENAI API ERROR: %s', e)

    ensure_table(conn)

    # 1. Run the data processing pipeline on all clusters.
    for cluster_id in TARGET_CLUSTERS:
        run_cluster(conn, cluster_id)

    # 2. Create PDF
    cluster_data = []
    for cluster_id in TARGET_CLUSTERS:
        payload = get_best_cluster_payload(conn, cluster_id)
        if payload:
            cluster_data.append(payload)

    output = f"pain_point_report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    pdf = PDFservice(cluster_data, output)
    pdf.build_pdf()

    conn.close()

if __name__ == "__main__":
    main()