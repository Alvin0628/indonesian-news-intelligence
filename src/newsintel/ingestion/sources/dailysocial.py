from newsintel.ingestion.parser import parse
HOST = 'dailysocial.id'
URL_PATTERN = '/post/'
BODY_SELECTOR = '.post-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
