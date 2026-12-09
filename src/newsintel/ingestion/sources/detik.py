from newsintel.ingestion.parser import parse
HOST = 'detik.com'
URL_PATTERN = '/d-\\d+'
BODY_SELECTOR = '.detail__body-text'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
