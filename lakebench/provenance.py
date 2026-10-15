import hashlib
from urllib.parse import urlsplit, urlunsplit


def game_resource_record(response):
    address = urlsplit(response.url)
    if not address.path.lower().endswith(".swf"):
        return None
    record = {"url": urlunsplit((address.scheme, address.netloc, address.path, "", "")),
              "status": response.status}
    try:
        contents = response.body()
        record.update(sha256=hashlib.sha256(contents).hexdigest(), size_bytes=len(contents))
    except Exception as error:
        record["hash_error"] = type(error).__name__
    return record
