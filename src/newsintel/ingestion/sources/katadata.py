from newsintel.ingestion.parser import parse
HOST = 'katadata.co.id'
URL_PATTERN = '/[^/]+/[^/]+/'
BODY_SELECTOR = '.article-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
