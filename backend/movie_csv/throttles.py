"""Request limits. Counters live in the Django cache: with no REDIS_URL that is LocMemCache,
so they are per process and reset on a restart or deploy."""
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


def client_ip(request):
    # Take the LAST X-Forwarded-For entry: that's the one appended by the
    # proxy in front of us. Earlier entries are client-supplied and spoofable.
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    return forwarded.split(",")[-1].strip() if forwarded else request.META.get("REMOTE_ADDR", "")


class ClientIPAnonThrottle(AnonRateThrottle):
    # DRF's default keys on the whole X-Forwarded-For header, which a client can vary at will.
    def get_ident(self, request):
        return client_ip(request)


class WriteThrottle(UserRateThrottle):
    """Tighter per-user cap on POSTs, shared by every view that lists it. Reads pass."""
    scope = "writes"

    def allow_request(self, request, view):
        if request.method != "POST":
            return True
        return super().allow_request(request, view)


class AgeConfirmationThrottle(UserRateThrottle):
    scope = "age_confirmation"
