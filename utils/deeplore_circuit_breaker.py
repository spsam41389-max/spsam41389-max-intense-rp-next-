import time
import asyncio

class AiCircuitBreaker:
    _open = False
    _failures = 0
    _opened_at = 0.0
    _half_open_probe_in_flight = False
    _probe_timestamp = 0.0
    
    COOLDOWN = 30.0  # seconds
    PROBE_TIMEOUT = 60.0  # seconds
    THRESHOLD = 2

    _lock = asyncio.Lock()

    @classmethod
    async def is_open(cls) -> bool:
        async with cls._lock:
            if not cls._open:
                return False
            now = time.time()
            if now - cls._opened_at > cls.COOLDOWN:
                if cls._half_open_probe_in_flight:
                    if now - cls._probe_timestamp > cls.PROBE_TIMEOUT:
                        return False  # Stale probe timeout
                    return True  # Probe in flight, block others
                return False  # Cooldown expired, ready to probe
            return True  # Still open/cooldown active

    @classmethod
    async def try_acquire_probe(cls) -> bool:
        async with cls._lock:
            if not cls._open:
                return True
            now = time.time()
            if now - cls._opened_at > cls.COOLDOWN:
                if cls._half_open_probe_in_flight:
                    if now - cls._probe_timestamp > cls.PROBE_TIMEOUT:
                        # Probe stale, reset and acquire
                        pass
                    else:
                        return False  # block, probe already running
                cls._half_open_probe_in_flight = True
                cls._probe_timestamp = now
                return True
            return False

    @classmethod
    async def record_success(cls):
        async with cls._lock:
            cls._open = False
            cls._failures = 0
            cls._opened_at = 0.0
            cls._half_open_probe_in_flight = False

    @classmethod
    async def record_failure(cls):
        async with cls._lock:
            cls._half_open_probe_in_flight = False
            cls._failures += 1
            if cls._failures >= cls.THRESHOLD:
                cls._open = True
                cls._opened_at = time.time()
