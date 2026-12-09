from newsintel.ingestion.parser import parse
HOST = 'antaranews.com'
URL_PATTERN = '/berita/\\d+/'
BODY_SELECTOR = '.post-content, .article-content'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
