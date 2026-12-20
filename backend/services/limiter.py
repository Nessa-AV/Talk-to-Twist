"""Rate limiting. In-memory storage is fine for one server process;
switch storage_uri to Redis if you ever run several."""
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")