from rest_framework.throttling import AnonRateThrottle


class AdminLoginThrottle(AnonRateThrottle):
    scope = "admin_login"
    rate = "5/minute"
