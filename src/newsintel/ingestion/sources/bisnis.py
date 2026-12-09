from newsintel.ingestion.parser import parse
HOST = 'bisnis.com'
URL_PATTERN = '/read/\\d{8}/'
BODY_SELECTOR = '.detailsContent'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
