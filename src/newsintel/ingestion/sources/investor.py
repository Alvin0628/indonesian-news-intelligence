from newsintel.ingestion.parser import parse
HOST = 'investor.id'
URL_PATTERN = '/[^/]+/\\d+/'
BODY_SELECTOR = '.article-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
