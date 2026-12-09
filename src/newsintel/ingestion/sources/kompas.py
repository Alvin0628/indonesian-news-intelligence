from newsintel.ingestion.parser import parse
HOST = 'kompas.com'
URL_PATTERN = '/read/\\d{4}/'
BODY_SELECTOR = '.read__content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
