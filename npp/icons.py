"""Line icons for section headings and the menu (Brent, Dec 12, 2026: no emoji in headings or the menu).

Plain 24px line drawings in the stroke colour of the text around them (currentColor), the way Clubhouse Tonight
does it. They are decoration: aria-hidden, so a screen reader reads only the words beside them.
"""

PATHS = {
    "tv": '<rect x="3" y="7.5" width="18" height="12.5" rx="2.6"/><path d="m8 3 4 4.5L16 3"/>',
    "new": '<path d="M11 3.5 12.9 9l5.6 1.9-5.6 1.9L11 18.3l-1.9-5.5-5.6-1.9L9.1 9z"/><path d="M19 15v5M16.5 17.5h5"/>',
    "browse": ('<rect x="3.5" y="3.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.8"/>'
               '<rect x="3.5" y="13.5" width="7" height="7" rx="1.8"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.8"/>'),
    "mug": '<path d="M4.5 8.5h11.5v6a5.5 5.5 0 0 1-5.5 5.5h-.5a5.5 5.5 0 0 1-5.5-5.5z"/><path d="M16 10.5h1.5a2.6 2.6 0 0 1 0 5.2H16M8 2.8c-.7 1.1.7 2 0 3.2M12 2.8c-.7 1.1.7 2 0 3.2"/>',
    "star": '<path d="m12 3.3 2.7 5.4 6 .9-4.4 4.2 1 5.9L12 16.9l-5.3 2.8 1-5.9-4.3-4.2 6-.9z"/>',
    "live": '<circle cx="12" cy="12" r="2.4"/><path d="M8 16a5.7 5.7 0 0 1 0-8M16 8a5.7 5.7 0 0 1 0 8M5.2 18.8a9.6 9.6 0 0 1 0-13.6M18.8 5.2a9.6 9.6 0 0 1 0 13.6"/>',
    "calendar": '<rect x="3.5" y="5" width="17" height="15.5" rx="2.6"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',
    "gift": ('<rect x="3.5" y="8" width="17" height="4.2" rx="1.2"/><path d="M5 12.2v8.3h14v-8.3M12 8v12.5"/>'
             '<path d="M12 8c-1.6-3.9-5.6-3.6-4.8-1.2C7.6 8 9.7 8 12 8zm0 0c1.6-3.9 5.6-3.6 4.8-1.2C16.4 8 14.3 8 12 8z"/>'),
    "play": '<circle cx="12" cy="12" r="8.6"/><path d="m10.2 8.4 5.4 3.6-5.4 3.6z"/>',
    "clock": '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.2V12l3.2 2"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h10"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
}


def icon(name: str, cls: str = "hi") -> str:
    """An inline line icon. cls "hi" sits before a heading's words; "ni" is a menu icon."""
    return (f'<svg class="{cls}" viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
            f'{PATHS[name]}</svg>')
