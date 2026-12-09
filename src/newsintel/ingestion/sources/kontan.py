from newsintel.ingestion.parser import parse
HOST = 'kontan.co.id'
URL_PATTERN = '/news/'
BODY_SELECTOR = '.tmpt-desk-kon'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
