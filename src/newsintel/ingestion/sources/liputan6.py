from newsintel.ingestion.parser import parse
HOST = 'liputan6.com'
URL_PATTERN = '/read/\\d+'
BODY_SELECTOR = '.article-content-body'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
