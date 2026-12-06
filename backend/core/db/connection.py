"""
Shared MongoDB connection manager.

A single MongoClient instance is reused across the process lifetime.
Configuration is read from Django settings (which reads environment variables).
"""

import logging
import threading    
from typing import Optional

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import ConnectionFailure, ConfigurationError

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_client: Optional[MongoClient] = None


def get_client() -> MongoClient:
    """Return the application-wide MongoClient, creating it on first call."""
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = _create_client()
    return _client


def _create_client() -> MongoClient:
    from django.conf import settings

    uri = settings.MONGODB_URI
    max_pool = settings.MONGODB_MAX_POOL_SIZE
    min_pool = settings.MONGODB_MIN_POOL_SIZE
    server_sel_timeout = settings.MONGODB_SERVER_SELECTION_TIMEOUT_MS
    connect_timeout = settings.MONGODB_CONNECT_TIMEOUT_MS

    try:
        client = MongoClient(
            uri,
            maxPoolSize=max_pool,
            minPoolSize=min_pool,
            serverSelectionTimeoutMS=server_sel_timeout,
            connectTimeoutMS=connect_timeout,
            retryWrites=True,
            retryReads=True,
        )
        # Verify connection immediately
        client.admin.command("ping")
        logger.info("MongoDB connection established successfully.")
        return client
    except (ConnectionFailure, ConfigurationError) as exc:
        logger.error("Failed to connect to MongoDB: %s", exc)
        raise


def get_db() -> Database:
    """Return the configured application database."""
    from django.conf import settings

    return get_client()[settings.MONGODB_DATABASE]


def close_client() -> None:
    """Close the MongoClient. Intended for use in tests or shutdown hooks."""
    global _client
    with _lock:
        if _client is not None:
            _client.close()
            _client = None
            logger.info("MongoDB connection closed.")
