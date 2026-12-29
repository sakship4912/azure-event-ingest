"""Azure Functions entry point. Event Grid puts a message in the queue for each new file."""

import json
import logging
import os

import azure.functions as func
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient

from ingest.pipeline import blob_name, ingest_file

app = func.FunctionApp()


class BlobStore:
    def __init__(self):
        self.client = BlobServiceClient(os.environ["DATA_BLOB_URL"], DefaultAzureCredential())

    def read(self, container, name):
        return self.client.get_blob_client(container, name).download_blob().readall()

    def write(self, container, name, body):
        self.client.get_blob_client(container, name).upload_blob(body, overwrite=True)


# A message that fails five times moves to new-files-poison, so no file is lost silently.
@app.queue_trigger(arg_name="message", queue_name="new-files", connection="DataStorage")
def ingest(message: func.QueueMessage) -> None:
    summary = ingest_file(BlobStore(), blob_name(json.loads(message.get_body())))
    logging.info(json.dumps(summary))
