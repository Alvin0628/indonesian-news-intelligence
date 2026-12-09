from newsintel.ingestion.parser import parse
HOST = 'cnbcindonesia.com'
URL_PATTERN = '/\\d{14}-\\d+-\\d+/'
BODY_SELECTOR = '.detail-text'
def parse_article(html):
    return parse(html, BODY_SELECTOR)
