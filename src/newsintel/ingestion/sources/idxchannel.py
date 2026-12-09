from newsintel.ingestion.parser import parse
HOST = 'idxchannel.com'
URL_PATTERN = '/[^/]+/[^/]+'
BODY_SELECTOR = '.detail-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
