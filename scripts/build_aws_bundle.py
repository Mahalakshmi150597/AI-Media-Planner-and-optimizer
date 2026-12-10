"""Package only the backend for AWS SAM.
Run: python -m scripts.build_aws_bundle (then sam build --template-file infra/template.yaml)
"""
from pathlib import Path
import shutil
root=Path(__file__).resolve().parents[1]
bundle=root/'dist'/'lambda'
if bundle.exists():shutil.rmtree(bundle)
(bundle/'backend').mkdir(parents=True)
for p in (root/'backend').glob('*.py'):
    shutil.copy2(p,bundle/'backend'/p.name)
shutil.copy2(root/'infra'/'lambda-requirements.txt',bundle/'requirements.txt')
(bundle/'data').mkdir(exist_ok=True)
shutil.copy2(root/'data'/'CH031_runtime_datasets.zip',bundle/'data'/'CH031_runtime_datasets.zip')
print('Bundled backend at',bundle)
