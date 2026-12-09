from newsintel.ingestion.parser import parse
HOST = 'tempo.co'
URL_PATTERN = '/[^/]+/[^/]+'
BODY_SELECTOR = '.detail-in'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
