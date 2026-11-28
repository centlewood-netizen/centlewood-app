import re

from django import template
from django.utils.html import format_html, format_html_join


register = template.Library()
URL_PATTERN = re.compile(r'https?://[^\s<>"\']+|www\.[^\s<>"\']+', re.IGNORECASE)
TRAILING_PUNCTUATION = '.,!?;:)]}'


@register.filter
def linkify_urls(value):
    text = str(value or '')
    paragraphs = []

    for line in text.splitlines() or ['']:
        parts = []
        cursor = 0
        for match in URL_PATTERN.finditer(line):
            url = match.group()
            clean_url = url.rstrip(TRAILING_PUNCTUATION)
            if not clean_url:
                continue
            end = match.start() + len(clean_url)
            parts.append(format_html('{}', line[cursor:match.start()]))
            href = clean_url if clean_url.lower().startswith(('http://', 'https://')) else f'https://{clean_url}'
            parts.append(format_html(
                '<a href="{}" target="_blank" rel="noopener noreferrer">{}</a>',
                href,
                clean_url,
            ))
            parts.append(format_html('{}', line[end:match.end()]))
            cursor = match.end()
        parts.append(format_html('{}', line[cursor:]))
        paragraphs.append(format_html_join('', '{}', ((part,) for part in parts)))

    return format_html_join('', '<p>{}</p>', ((paragraph,) for paragraph in paragraphs))
