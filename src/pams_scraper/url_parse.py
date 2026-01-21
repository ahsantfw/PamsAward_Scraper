"""URL parsing utilities for extracting Public Abstract URLs from JavaScript."""

import re
import urllib.parse
from typing import Optional

from .config import BASE_URL


def extract_url_from_onclick(onclick_or_href: str) -> Optional[str]:
    """
    Extract and normalize the Public Abstract URL from a JavaScript onclick/href.
    
    Handles formats like:
    - javascript:OpenPopupWithMenuBar("..%2f..%2fInterface%2fCommon%2fViewPublicAbstract.aspx%3frv%3d...", ...)
    - javascript:OpenPopupWithMenuBar('/WebPAMSExternal/Interface/Common/ViewPublicAbstract.aspx?rv=...', ...)
    
    Args:
        onclick_or_href: The onclick or href attribute value
        
    Returns:
        Normalized absolute URL or None if extraction failed
    """
    if not onclick_or_href or onclick_or_href == "#":
        return None
    
    # Look for OpenPopupWithMenuBar function call
    match = re.search(r'OpenPopupWithMenuBar\(["\']([^"\']+)["\']', onclick_or_href)
    if not match:
        return None
    
    raw_url = match.group(1)
    
    # URL-decode if needed (handles %2f, %3f, etc.)
    decoded_url = urllib.parse.unquote(raw_url)
    
    # Normalize relative paths
    if decoded_url.startswith("../"):
        # Convert ../../Interface/Common/... to /WebPAMSExternal/Interface/Common/...
        # Count the number of ../
        parts = decoded_url.split("/")
        # Remove .. parts and reconstruct
        cleaned_parts = [p for p in parts if p and p != ".."]
        decoded_url = "/WebPAMSExternal/" + "/".join(cleaned_parts)
    
    # Make absolute
    if decoded_url.startswith("/"):
        return BASE_URL + decoded_url
    elif decoded_url.startswith("http"):
        return decoded_url
    else:
        # Relative path without leading slash
        return f"{BASE_URL}/WebPAMSExternal/{decoded_url}"
