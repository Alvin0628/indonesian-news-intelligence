from newsintel.ingestion.parser import parse
HOST = 'tek.id'
URL_PATTERN = '/[^/]+/[^/]+'
BODY_SELECTOR = '.article-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
