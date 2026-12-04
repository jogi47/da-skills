"""Upload files to an Azure DevOps work item as attachments. Called by `ado.py attach --apply`.

`az devops invoke` only sends text bodies, so it cannot upload an image. This helper runs under the
Azure CLI's own Python and uses the azure-devops extension's bundled SDK client, which signs in the
same way `az boards` does (no token is read or printed here).

Usage (normally via ado.py): <az python> -I ado_upload.py <org> <project> <work item id> <file>...
Prints one JSON object: {"attached": [{"file": ..., "url": ...}], "skipped": [...]}.
"""
import json
import os
import sys


def main():
    org, project, item_id, files = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4:]
    sys.path.insert(0, os.path.expanduser("~/.azure/cliextensions/azure-devops"))
    from azext_devops.dev.common.services import get_work_item_tracking_client
    from azext_devops.devops_sdk.v5_0.work_item_tracking.models import JsonPatchOperation

    client = get_work_item_tracking_client(org)
    item = client.get_work_item(item_id, expand="Relations")
    existing = {(r.attributes or {}).get("name") for r in (item.relations or []) if r.rel == "AttachedFile"}

    attached, skipped, ops = [], [], []
    for path in files:
        name = os.path.basename(path)
        if name in existing:
            skipped.append(name)
            continue
        with open(path, "rb") as fh:
            ref = client.create_attachment(fh, project=project, file_name=name)
        ops.append(JsonPatchOperation(op="add", path="/relations/-",
                                      value={"rel": "AttachedFile", "url": ref.url,
                                             "attributes": {"comment": "", "name": name}}))
        attached.append({"file": name, "url": ref.url})
    if ops:
        client.update_work_item(ops, item_id, project=project)
    print(json.dumps({"attached": attached, "skipped": skipped}))


if __name__ == "__main__":
    main()
