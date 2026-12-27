"""Bounded exact request lookup for durable Spug jobs."""
import re

from executor import require


def lookup_request(jobs, request_id):
    require(isinstance(request_id, str) and re.fullmatch(r'[a-zA-Z0-9-]{8,80}', request_id),
            'Invalid request identity')
    rows = [job for job in jobs if job.get('requestId') == request_id]
    require(len(rows) <= 1, 'Multiple jobs share request identity')
    if not rows:
        return dict(found=False, requestId=request_id)
    return dict(found=True, requestId=request_id, job=rows[0])
