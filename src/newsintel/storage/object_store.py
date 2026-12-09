import os,gzip,hashlib
import boto3
class Store:
    def __init__(self):
        self.client=boto3.client('s3',endpoint_url=os.environ['S3_ENDPOINT_URL'],aws_access_key_id=os.environ['S3_ACCESS_KEY'],aws_secret_access_key=os.environ['S3_SECRET_KEY'],region_name='auto')
        self.bucket=os.environ.get('RAW_BUCKET','newsintel-raw')
    def save(self,source,html):
        digest=hashlib.sha256(html).hexdigest();key=f'{source}/{digest}.html.gz'
        self.client.put_object(Bucket=self.bucket,Key=key,Body=gzip.compress(html,mtime=0))
        return key,digest
    def read(self,key,digest):
        html=gzip.decompress(self.client.get_object(Bucket=self.bucket,Key=key)['Body'].read())
        if hashlib.sha256(html).hexdigest()!=digest: raise ValueError('checksum mismatch')
        return html
