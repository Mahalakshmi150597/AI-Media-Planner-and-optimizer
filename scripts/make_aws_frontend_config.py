"""Create the public configuration artifact after CloudFormation deployment.
All values are PUBLIC OAuth metadata, never a secret or private credential.
Example:
 python -m scripts.make_aws_frontend_config --site-url https://dxxx.cloudfront.net/ \
   --cognito-domain https://prefix.auth.us-east-1.amazoncognito.com \
   --client-id xxx
"""
import argparse
import json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('--site-url',required=True)
p.add_argument('--cognito-domain',required=True)
p.add_argument('--client-id',required=True)
p.add_argument('--out',default='dist/frontend/config.json')
a=p.parse_args()
if not a.site_url.startswith('https://') or not a.cognito_domain.startswith('https://'):
    p.error('Both URLs must use HTTPS')
output=Path(a.out)
output.parent.mkdir(parents=True,exist_ok=True)
output.write_text(json.dumps({'mode':'aws','apiBase':'','redirectUri':a.site_url,
                              'cognitoDomain':a.cognito_domain.rstrip('/'),'clientId':a.client_id},indent=2))
print('Created public OAuth config at',output)
