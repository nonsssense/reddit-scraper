# Every SQL query locating here


# .......................... queries for GET_Subreddits_Names.py module ........................
SUBREDDIT_INSERT_QUERY = "INSERT INTO subreddits (sub_name)\nVALUES %s\nON CONFLICT (sub_name) DO NOTHING"
#.............................................................................................




# .......................... queries for GET_Posts.py module ........................
POSTS_INSERT_QUERY = """
INSERT INTO sub_reddits_posts(reddit_post_id, subreddit_id, title, body, author, score, created_utc)
VALUES %s
ON CONFLICT (reddit_post_id) DO NOTHING
"""

POSTS_SELECT_QUERY = "SELECT sub_id, sub_name FROM subreddits WHERE sub_name ~* '(startup|startups|business|entrepreneur|saas|product|founder|founders|sidehustle|sideproject|indiehackers|build|launch|app|software|developer|programming|coding|webdev|datascience|machinelearning|ai|ml|llm|chatgpt|data|analytics|marketing|growth|seo|sales|leadgen|leadgeneration|traffic|advertising|agency|freelance|consulting|copywriting|design|ux|ui|productivity|automation|nocode|lowcode|fintech|crypto|blockchain|trading|investing|stocks|economics|realestate|jobs|job|career|careers|recruiting|resume|interview|linkedin|remotework|freelancer|gig|delivery|uber|doordash|amazonflex|courier|logistics|warehouse|study|college|university|student|education|learn|course|bootcamp|selfimprovement|lifestyle|productivity|mentalhealth|fitness|health|nutrition|diet|sleep|relationships|dating|community|startupideas|ideas|entrepreneurship)'"
#.......................................................................................




# .......................... queries for GET_Posts.py module ........................
COMMENTS_SELECT_QUERY = """
        SELECT reddit_post_id 
        FROM subreddits_posts
        WHERE
        (
        title ~* '(problem|issue|struggle|pain|annoy|frustrat|sucks|hate|stupid|dumb|broken|buggy|laggy|glitch|unusable|pain in the ass|huge pain|major pain|massive pain|why (is|isn''t) there|why can''t i|how do (you|people)|any way to|is there (a|any) (tool|app|software|service)|looking for (a|an)? (tool|app|software|service)|need (a|an)? (tool|app|software)|recommend (a|an)? (tool|app|software)|tool for|app for|software for|browser extension|wish there was|would be great if|should add|feature request|missing feature|suggest|propos|idea for|startup idea|side project|mvp|build (a|an)? (app|tool)|workflow|inefficien|manual process|manually|copy paste|spreadsheet|excel|google sheet|automate|automation|script|bot|api for|integrat|workaround|hacky|janky|kludge|current workflow|right now i|i currently (use|have to|do)|we currently (use|have to|do)|i still have to|we still have to|our workaround|the workaround|we ended up building|we ended up making|we built our own|we made our own|we hacked together|this drives me crazy|drives me insane|really frustrating|extremely frustrating|there should be (a|an)? (tool|app|software)|lack(s|ing)? (feature|support)|doesn''t support|no support for|doesn''t integrate|no integration with|same problem|same issue|i have the same problem|i have the same issue|ran into this|ran into the same issue|this happens to me|happens to me too|been dealing with this|been struggling with|still struggling with|can''t find a tool|can''t find an app|nothing seems to work|nothing works|none of the tools|none of the apps)'
        OR
        body ~* '(problem|issue|struggle|pain|annoy|frustrat|sucks|hate|stupid|dumb|broken|buggy|laggy|glitch|unusable|pain in the ass|huge pain|major pain|massive pain|why (is|isn''t) there|why can''t i|how do (you|people)|any way to|is there (a|any) (tool|app|software|service)|looking for (a|an)? (tool|app|software|service)|need (a|an)? (tool|app|software)|recommend (a|an)? (tool|app|software)|tool for|app for|software for|browser extension|wish there was|would be great if|should add|feature request|missing feature|suggest|propos|idea for|startup idea|side project|mvp|build (a|an)? (app|tool)|workflow|inefficien|manual process|manually|copy paste|spreadsheet|excel|google sheet|automate|automation|script|bot|api for|integrat|workaround|hacky|janky|kludge|current workflow|right now i|i currently (use|have to|do)|we currently (use|have to|do)|i still have to|we still have to|our workaround|the workaround|we ended up building|we ended up making|we built our own|we made our own|we hacked together|this drives me crazy|drives me insane|really frustrating|extremely frustrating|there should be (a|an)? (tool|app|software)|lack(s|ing)? (feature|support)|doesn''t support|no support for|doesn''t integrate|no integration with|same problem|same issue|i have the same problem|i have the same issue|ran into this|ran into the same issue|this happens to me|happens to me too|been dealing with this|been struggling with|still struggling with|can''t find a tool|can''t find an app|nothing seems to work|nothing works|none of the tools|none of the apps)'
        )
        LIMIT 50000
        """

COMMENTS_INSERT_QUERY = """
            INSERT INTO subreddit_posts_comments (reddit_comment_id, post_id, body, author, score, created_utc, parent_id)
            VALUES %s
            ON CONFLICT (reddit_comment_id) DO NOTHING
            """
#.......................................................................................




#.......................... queries for clustering.py module ........................
CLUSTER_SELECT_QUERY = """
SELECT 
    c.post_id,
    p.title,
    p.body AS post_body,
    STRING_AGG(c.body, ' ') AS comments_text
FROM subreddit_posts_comments c
JOIN subreddits_posts p 
    ON c.post_id = p.reddit_post_id
WHERE 
    c.body IS NOT NULL
    AND length(c.body) > 20
    AND c.author != 'AutoModerator'
GROUP BY 
    c.post_id, p.title, p.body
"""

CLUSTER_INSERT_QUERY = """
INSERT INTO documents (post_id, body, embedding)
VALUES %s
ON CONFLICT (post_id) DO UPDATE
SET body = EXCLUDED.body,
    embedding = EXCLUDED.embedding
"""

SECOND_CLUSTER_SELECT_QUERY = """
SELECT post_id, body, embedding
FROM documents
WHERE embedding IS NOT NULL
"""

CLUSTER_UPDATE_QURY = """
UPDATE documents
SET cluster_id = %s
WHERE post_id = %s
"""

#.......................................................................................




#.......................... queries for clustering.py module ........................
BATCH_APPEND_SELECT_QUERY = """
    SELECT cluster_id, COUNT(*) as size
    FROM documents
    WHERE cluster_id != -1
    GROUP BY cluster_id
    ORDER BY size DESC
"""

BATCH_APPEND_INSERT_QUERY = """
    INSERT INTO document_batches (cluster_id, body, batch_size)
    VALUES (%s, %s, %s)
    """

SECOND_BATCH_APPEND_SELECT_QUERY = """
    SELECT body
    FROM documents
    WHERE cluster_id = %s
    """
#.......................................................................................




#.......................... queries for clustering.py module ........................
BATCH_ANALYZE_UPDATE_QUERY_FOR_VALID = """
        UPDATE document_batches
        SET
            status = 'invalid_json',
            attempts = attempts + 1,
            raw_response = %s,
            last_error = 'json_decode_error',
            processed_at = NOW()
        WHERE batch_id = %s
    """

BATCH_ANALYZE_UPDATE_QUERY_FOR_INVALID = """
        UPDATE document_batches
        SET
            status = 'invalid_json',
            attempts = attempts + 1,
            raw_response = %s,
            last_error = 'json_decode_error',
            processed_at = NOW()
        WHERE batch_id = %s
    """

BATCH_ANALYZE_UPDATE_QUERY_FOR_FAILED = """
        UPDATE document_batches
        SET
            status = 'failed',
            attempts = attempts + 1,
            last_error = %s,
            processed_at = NOW()
        WHERE batch_id = %s
    """

BATCH_ANALYZE_UPDATE_QUERY_FOR_QUOTA_EXCEEDED = """
        UPDATE document_batches
        SET
            status = 'quota_exceeded',
            last_error = %s,
            processed_at = NOW()
        WHERE batch_id = %s
    """


BATCH_ANALYZE_SELECT_QUERY = """
    SELECT batch_id, cluster_id, body
    FROM document_batches
    WHERE status = 'pending'
    ORDER BY batch_id
"""

BATCH_ANALYZE_UPDATE_QUERY_FOR_ANALYZE = """
            UPDATE document_batches
            SET status = 'processing', started_at = NOW()
            WHERE batch_id = %s
        """

BATCH_ANALYZE_UPDATE_QUERY_ROLLBACK = """
            UPDATE document_batches
            SET
                status = 'failed',
                attempts = attempts + 1,
                last_error = %s,
                processed_at = NOW()
            WHERE batch_id = %s
        """
#.......................................................................................


#.......................... queries for analysis pattern.py module ........................
ANALYSIS_PATTERN_SELECT_QUERY = """
SELECT body, title
FROM subreddits_posts
WHERE(
body ~* '(how (do|can) (i|you)|how are (you|people)|any (tool|app|software|service) for|is there (a|any) (tool|app|software|service)|looking for (a|an)? (tool|app|software|service)|need (a|an)? (tool|app|software|service)|recommend (a|an)? (tool|app|software|service)|why (is|isn''t) there|why can''t (i|we)|does anyone know (a|any) (tool|app|software|service)|what do you use for|what''s the best (tool|app|software|service)|any alternative to|alternative to|switching from|tool for|app for|software for|platform for|workflow for|system for|manual process|manually|copy paste|spreadsheet|excel|google sheets?|workaround|hacky|janky|kludge|script for|automate|automation|integrat(e|ion)|api for|missing feature|feature request|should add|lack(s|ing)? (feature|support)|doesn''t support|no support for|doesn''t integrate|no integration with|this is annoying|frustrating|pain in the ass|huge pain|massive pain|drives me crazy|drives me insane|really frustrating|extremely frustrating)'
AND
title ~* '(how (do|can) (i|you)|how are (you|people)|any (tool|app|software|service) for|is there (a|any) (tool|app|software|service)|looking for (a|an)? (tool|app|software|service)|need (a|an)? (tool|app|software|service)|recommend (a|an)? (tool|app|software|service)|why (is|isn''t) there|why can''t (i|we)|does anyone know (a|any) (tool|app|software|service)|what do you use for|what''s the best (tool|app|software|service)|any alternative to|alternative to|switching from|tool for|app for|software for|platform for|workflow for|system for|manual process|manually|copy paste|spreadsheet|excel|google sheets?|workaround|hacky|janky|kludge|script for|automate|automation|integrat(e|ion)|api for|missing feature|feature request|should add|lack(s|ing)? (feature|support)|doesn''t support|no support for|doesn''t integrate|no integration with|this is annoying|frustrating|pain in the ass|huge pain|massive pain|drives me crazy|drives me insane|really frustrating|extremely frustrating)'
)
"""
#.......................................................................................