"""SQLite local storage and DynamoDB staging provider with optimistic concurrency."""
import copy
from contextlib import contextmanager
import json
import os
import sqlite3
from typing import Any

class Conflict(Exception): pass
class NotFound(Exception): pass
class StoreLimit(Exception): pass

class SqliteStore:
    @contextmanager
    def _db(self):
        connection=sqlite3.connect(self.path,timeout=5)
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def __init__(self, path: str):
        self.path=path
        os.makedirs(os.path.dirname(os.path.abspath(path)),exist_ok=True)
        with self._db() as db:
            db.execute('CREATE TABLE IF NOT EXISTS campaigns (id TEXT PRIMARY KEY, workspace TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS idx_workspace ON campaigns(workspace)')

    def read(self, campaign_id: str, workspace: str) -> dict:
        with self._db() as db:
            row=db.execute('SELECT payload FROM campaigns WHERE id=? AND workspace=?',(campaign_id,workspace)).fetchone()
        if not row: raise NotFound('Campaign not found in your workspace')
        return json.loads(row[0])

    def list(self, workspace: str) -> list[dict]:
        with self._db() as db:
            rows=db.execute('SELECT payload FROM campaigns WHERE workspace=? ORDER BY rowid DESC',(workspace,)).fetchall()
        return [json.loads(row[0]) for row in rows]

    def create(self, doc: dict):
        with self._db() as db:
            db.execute('INSERT INTO campaigns(id,workspace,revision,payload) VALUES (?,?,?,?)',
                       (doc['id'],doc['workspace'],doc['revision'],json.dumps(doc)))

    def save(self, doc: dict, expected_revision: int):
        new=copy.deepcopy(doc)
        new['revision'] = expected_revision + 1
        with self._db() as db:
            cursor=db.execute('UPDATE campaigns SET revision=?,payload=? WHERE id=? AND workspace=? AND revision=?',
                              (new['revision'],json.dumps(new),new['id'],new['workspace'],expected_revision))
            if cursor.rowcount != 1: raise Conflict('Record changed since it was loaded; refresh and review again')
        return new

    def count(self, workspace: str) -> int:
        with self._db() as db:
            return db.execute('SELECT count(*) FROM campaigns WHERE workspace=?',(workspace,)).fetchone()[0]

class DynamoStore:
    """Optional AWS provider. Backing table PK=id and GSI workspace-index.
    Staging guard: stay far below DynamoDB's 400 KiB item limit; in a production
    design, performance observations belong in partitioned S3 rather than the
    campaign item payload.
    """
    @staticmethod
    def payload(doc: dict) -> str:
        encoded=json.dumps(doc)
        if len(encoded.encode('utf-8'))>300_000:
            raise StoreLimit('Campaign is too large for the DynamoDB staging item; split daily performance into smaller batches or migrate raw observations to S3')
        return encoded
    def __init__(self, table: str, region: str | None=None):
        import boto3
        self.table=boto3.resource('dynamodb',region_name=region).Table(table)

    def read(self, campaign_id: str, workspace: str) -> dict:
        response=self.table.get_item(Key={'id':campaign_id}, ConsistentRead=True)
        item=response.get('Item')
        if not item or item['workspace']!=workspace:
            raise NotFound('Campaign not found in your workspace')
        return json.loads(item['payload'])

    def list(self, workspace: str) -> list[dict]:
        from boto3.dynamodb.conditions import Key
        r=self.table.query(IndexName='workspace-index',KeyConditionExpression=Key('workspace').eq(workspace),Limit=100)
        items=r.get('Items',[])
        while 'LastEvaluatedKey' in r and len(items)<1000:
            r=self.table.query(IndexName='workspace-index',KeyConditionExpression=Key('workspace').eq(workspace),ExclusiveStartKey=r['LastEvaluatedKey'],Limit=100)
            items.extend(r.get('Items',[]))
        return sorted([json.loads(i['payload']) for i in items],key=lambda i:i['created_at'],reverse=True)

    def create(self, doc: dict):
        from botocore.exceptions import ClientError
        try:
            self.table.put_item(Item={'id':doc['id'],'workspace':doc['workspace'],'revision':doc['revision'],'payload':self.payload(doc)},ConditionExpression='attribute_not_exists(id)')
        except ClientError as e:
            if e.response.get('Error',{}).get('Code')=='ConditionalCheckFailedException': raise Conflict('Campaign already exists') from e
            raise

    def save(self, doc: dict, expected_revision: int):
        from botocore.exceptions import ClientError
        new=copy.deepcopy(doc)
        new['revision']=expected_revision+1
        try:
            self.table.update_item(Key={'id':doc['id']},UpdateExpression='SET #p=:p,#r=:next',
                                   ConditionExpression='#r=:old AND #w=:workspace',
                                   ExpressionAttributeNames={'#p':'payload','#r':'revision','#w':'workspace'},
                                   ExpressionAttributeValues={':p':self.payload(new),':next':expected_revision+1,':old':expected_revision,':workspace':doc['workspace']})
        except ClientError as e:
            if e.response.get('Error',{}).get('Code')=='ConditionalCheckFailedException': raise Conflict('Record changed since it was loaded; refresh and review again') from e
            raise
        return new

    def count(self, workspace: str) -> int:
        return len(self.list(workspace))
