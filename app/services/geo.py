from math import asin, cos, isfinite, radians, sin, sqrt


def distance(lat, lon, a, b):
    x, y = radians(a - lat), radians(b - lon)
    h = sin(x / 2) ** 2 + cos(radians(lat)) * cos(radians(a)) * sin(y / 2) ** 2
    return 12742000 * asin(sqrt(min(1, h)))


def check(place, lat, lon, accuracy):
    if not all(map(isfinite, (lat, lon, accuracy))) or not (
        -90 <= lat <= 90 and -180 <= lon <= 180 and accuracy > 0
    ):
        return "مختصات نامعتبر است."
    if accuracy > min(100, place.radius):
        return "دقت موقعیت پایین است. در فضای باز دوباره تلاش کنید."
    if distance(lat, lon, place.lat, place.lon) > place.radius:
        return "خارج از محدودهٔ مجاز هستید."
