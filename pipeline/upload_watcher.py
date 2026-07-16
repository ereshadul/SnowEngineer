"""
Watches the dropzone folder for the extract file being (re)written and
uploads it to Azure Blob Storage under the SAME blob name every time.

Why overwrite-based, not filename-timestamped:
    Azure emits a Microsoft.Storage.BlobCreated event on every successful
    PutBlob call -- including overwrites of an existing blob. That's what
    the ADF Storage Event Trigger listens for. So dropping the same filename
    repeatedly still fires the pipeline each time; you don't need a unique
    name per drop. The tradeoff is downstream idempotency: Snowpipe's file
    load history is keyed on file path + content hash, so re-uploading a
    CHANGED file with the same name is treated as a new load (good), but if
    the exact same bytes are re-uploaded it will be skipped (also good --
    prevents duplicate loads on retries).

Requires: pip install azure-storage-blob watchdog --break-system-packages

Environment variables expected:
    AZURE_STORAGE_CONNECTION_STRING
    AZURE_CONTAINER_NAME   (default: landing)
"""
import hashlib
import os
import time
from pathlib import Path

DROPZONE = Path(__file__).resolve().parent.parent / "dropzone"
FILE_NAME = "daily_sales_extract.csv"
CONTAINER = os.environ.get("AZURE_CONTAINER_NAME", "landing")
POLL_SECONDS = 5


def get_blob_client():
    from azure.storage.blob import BlobServiceClient
    conn_str = os.environ["AZURE_STORAGE_CONNECTION_STRING"]
    service = BlobServiceClient.from_connection_string(conn_str)
    container_client = service.get_container_client(CONTAINER)
    try:
        container_client.create_container()
    except Exception:
        pass  # already exists
    return container_client.get_blob_client(FILE_NAME)


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def watch_and_upload():
    path = DROPZONE / FILE_NAME
    last_hash = None
    print(f"Watching {path} every {POLL_SECONDS}s ... (Ctrl+C to stop)")
    while True:
        if path.exists():
            h = file_hash(path)
            if h != last_hash:
                blob_client = get_blob_client()
                with open(path, "rb") as f:
                    blob_client.upload_blob(f, overwrite=True)
                print(f"[{time.strftime('%X')}] change detected -> uploaded to "
                      f"{CONTAINER}/{FILE_NAME} (this PutBlob is what fires the "
                      f"Storage Event Trigger in ADF)")
                last_hash = h
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    watch_and_upload()
