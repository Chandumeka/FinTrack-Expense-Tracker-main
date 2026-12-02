"""
expenses/utils.py
-----------------
Small security helpers used by the views.
"""

from urllib.parse import urlparse

from django.utils.http import url_has_allowed_host_and_scheme

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_redirect_url(request, default):
    """
    Returns a redirect target that is guaranteed to stay on this website.

    The old code redirected to request.META["HTTP_REFERER"] without checking it
    (an "open redirect"). We now accept only URLs on our own host, looking first at
    a hidden "next" field and then at the Referer header.
    """
    candidates = (
        request.POST.get("next"),
        request.GET.get("next"),
        request.META.get("HTTP_REFERER"),
    )
    for url in candidates:
        if not url:
            continue
        allowed = url_has_allowed_host_and_scheme(
            url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
        )
        # Never bounce back to the page that is handling this request.
        if allowed and urlparse(url).path != request.path:
            return url
    return default


def sanitize_csv_cell(value):
    """
    Prevents CSV/Excel formula injection.

    A note such as =HYPERLINK(...) would execute as a formula when the exported
    file is opened in Excel. Prefixing an apostrophe makes Excel treat it as text.
    """
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value
