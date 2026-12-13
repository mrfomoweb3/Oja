"""Error reporting (spec §16). Sentry only when SENTRY_DSN is set.

Privacy (§15.4): no request bodies, no local variables in stack frames, no PII. Users'
messages, voice-note text and phone numbers must never leave for an error tracker."""

from __future__ import annotations

import structlog

from .config import settings

log = structlog.get_logger()


def init_sentry(component: str) -> bool:
    dsn = settings().sentry_dsn
    if not dsn:
        return False
    import sentry_sdk

    off = {"mode": "off"}
    sentry_sdk.init(
        dsn=dsn,
        environment=settings().app_env,
        max_request_body_size="never",
        traces_sample_rate=None,  # errors only, no tracing
        data_collection={  # type: ignore[arg-type]
            "user_info": False,
            "cookies": off,
            "http_headers": {"request": off},  # admin bearer token
            "http_bodies": [],
            "url_query_params": off,  # the board's share token (?t=)
            "stack_frame_variables": False,  # message text, phones
            "database_query_data": False,
            "gen_ai": {"inputs": False, "outputs": False},
            "queues": False,
        },
    )
    sentry_sdk.set_tag("component", component)
    log.info("sentry_on", component=component)
    return True
